"""Server resource sizing engine with separate Frontend/Backend and multi-project support."""

from __future__ import annotations

import math
from typing import Any

from core.config import load_benchmarks
from core.models import (
    ComponentBreakdown,
    ProjectCalculation,
    ProjectSpec,
    ServerCalculationResult,
    ServerConfig,
)


def _parse_rw_ratio(ratio_str: str) -> tuple[float, float]:
    """Parse 'read/write' ratio string like '70/30' into (read_frac, write_frac)."""
    try:
        parts = ratio_str.replace(":", "/").split("/")
        if len(parts) == 2:
            r = float(parts[0].strip())
            w = float(parts[1].strip())
            total = r + w
            if total > 0:
                return r / total, w / total
    except (ValueError, TypeError):
        pass
    return 0.7, 0.3


def _resolve_traffic(spec: ProjectSpec, benchmarks: dict[str, Any]) -> tuple[int, int, float, float]:
    """Resolve daily users, concurrent users, RPS, and example DB size."""
    scales = benchmarks["scale_examples"]
    if spec.scale_mode == "example" and spec.scale_example in scales:
        ex = scales[spec.scale_example]
        daily = int(ex["daily_users"])
        concurrent = int(ex["concurrent_users"])
        rps = float(spec.rps_override) if spec.rps_override is not None else float(ex["rps"])
        db_gb = spec.db_size_gb if spec.db_size_gb > 0 else float(ex["db_size_gb"])
        return daily, concurrent, rps, db_gb

    daily = max(0, spec.daily_users)
    concurrent = max(0, spec.concurrent_users)
    if spec.rps_override is not None:
        rps = float(spec.rps_override)
    else:
        # Approximate steady-peak RPS from concurrent users (~1 req per 6s per active user)
        rps = round(max(0.5, concurrent / 6.0), 2) if concurrent > 0 else round(max(0.1, daily / 5000.0), 2)
    return daily, concurrent, rps, spec.db_size_gb


def _pick_storage_tier(required_iops: int, required_mbps: int, preferred_tier: str, benchmarks: dict[str, Any]) -> str:
    """Return the preferred storage tier if sufficient, or upgrade to a capable tier."""
    profiles = benchmarks["storage_profiles"]
    ordered = ["hdd", "sata_ssd", "nvme_gen4", "nvme_raid10"]
    start_idx = ordered.index(preferred_tier) if preferred_tier in ordered else 1
    for tier_id in ordered[start_idx:]:
        prof = profiles[tier_id]
        if prof["max_iops"] >= required_iops and prof["max_throughput_mbps"] >= required_mbps:
            return tier_id
    return "nvme_raid10"


def _calculate_gpu(spec: ProjectSpec, benchmarks: dict[str, Any]) -> ComponentBreakdown:
    """Calculate GPU VRAM, GPU count, GPU class, and host CPU/RAM overhead."""
    if not spec.gpu_enabled:
        return ComponentBreakdown()

    workloads = benchmarks["gpu_workloads"]
    w_info = workloads.get(spec.gpu_workload, workloads["llm_inference"])
    streams = max(1, spec.gpu_concurrent_streams)

    if spec.gpu_workload in ("llm_inference", "ml_training"):
        quant_map = {"fp16": 1.0, "int8": 0.55, "int4": 0.32}
        if spec.gpu_workload == "ml_training":
            quant_map = {"fp16": 1.0, "int8": 0.75, "int4": 0.60}
        q_mult = quant_map.get(spec.quantization, 0.32)
        base_vram = spec.model_billions_params * w_info["vram_per_billion_fp16"] * q_mult
        kv_vram = streams * w_info["kv_cache_gb_per_stream"]
        required_vram = round(base_vram + kv_vram, 2)
    elif spec.gpu_workload == "video_transcoding":
        required_vram = round(streams * w_info["vram_gb_per_stream"], 2)
        host_ram = round(streams * w_info["host_ram_gb_per_stream"], 2)
        host_vcpu = round(streams * w_info["vcpu_per_stream"], 2)
        gpu_models = benchmarks["gpu_models"]
        chosen = next((g for g in gpu_models if g["vram_gb"] >= required_vram), gpu_models[-1])
        gpu_count = max(1, math.ceil(required_vram / chosen["vram_gb"]))
        return ComponentBreakdown(
            vcpu=host_vcpu,
            ram_gb=host_ram,
            disk_gb=20.0,
            gpu_vram_gb=required_vram,
            gpu_count=gpu_count,
            recommended_gpu_model=chosen["name"],
        )
    else:  # image_generation
        required_vram = round(w_info["base_vram_gb"] + streams * w_info["vram_gb_per_stream"], 2)

    gpu_models = benchmarks["gpu_models"]
    single_fit = next((g for g in gpu_models if g["vram_gb"] >= required_vram), None)
    if single_fit:
        chosen = single_fit
        gpu_count = 1
    else:
        chosen = next((g for g in gpu_models if g["id"] == "A100_80"), gpu_models[-1])
        gpu_count = max(1, math.ceil(required_vram / chosen["vram_gb"]))

    host_ram = round(max(8.0, required_vram * w_info.get("host_ram_multiplier", 1.5)), 2)
    host_vcpu = float(gpu_count * w_info.get("min_vcpu_per_gpu", 4))

    return ComponentBreakdown(
        vcpu=host_vcpu,
        ram_gb=host_ram,
        disk_gb=round(max(20.0, spec.model_billions_params * 2.5), 2),
        gpu_vram_gb=required_vram,
        gpu_count=gpu_count,
        recommended_gpu_model=chosen["name"],
    )


def calculate_project(spec: ProjectSpec, db_replication_multiplier: float = 1.0) -> ProjectCalculation:
    """Calculate resource breakdown for a single project (Frontend, Backend, DB/IOPS, GPU, Custom)."""
    benchmarks = load_benchmarks()
    daily_users, concurrent_users, rps, resolved_db_gb = _resolve_traffic(spec, benchmarks)
    warnings: list[str] = []

    # 1. Frontend calculation
    fe_map = benchmarks["frontend_packages"]
    fe_pkg = fe_map.get(spec.frontend_package, fe_map["none"])
    if spec.frontend_package == "none":
        frontend = ComponentBreakdown()
    else:
        is_ssr = bool(fe_pkg["is_ssr"])
        # Static bundles offloaded to CDN reduce origin CPU and bandwidth by ~85%
        origin_factor = 0.15 if (spec.offload_static_to_cdn and not is_ssr) else 1.0
        fe_ram = fe_pkg["base_ram_gb"] + (concurrent_users / 100.0) * (fe_pkg["ram_mb_per_100_concurrent"] / 1024.0)
        fe_vcpu = (rps / 100.0) * fe_pkg["vcpu_per_100_rps"] * origin_factor
        # Monthly egress: daily_users * 30 days * avg_page_kb * ~2 page loads/visit
        fe_bw_gb = (daily_users * 30.0 * fe_pkg["avg_page_kb"] * 2.0) / (1024.0 * 1024.0) * origin_factor
        frontend = ComponentBreakdown(
            vcpu=round(fe_vcpu, 3),
            ram_gb=round(fe_ram, 3),
            disk_gb=round(float(fe_pkg["disk_gb"]), 2),
            monthly_bandwidth_gb=round(fe_bw_gb, 2),
        )
        build_spike = float(fe_pkg["build_ram_spike_gb"]) if spec.include_build_spike else 0.0

    if spec.frontend_package == "none":
        build_spike = 0.0

    # 2. Backend calculation
    be_map = benchmarks["backend_frameworks"]
    be_fw = be_map.get(spec.backend_framework, be_map["none"])
    if spec.backend_framework == "none":
        backend = ComponentBreakdown()
        effective_backend_rps = 0.0
    else:
        # Cache hit ratio offloads backend compute
        effective_backend_rps = rps * (1.0 - 0.35 * spec.cache_hit_ratio)
        be_ram = be_fw["base_ram_gb"] + (concurrent_users / 100.0) * (be_fw["ram_mb_per_100_concurrent"] / 1024.0)
        be_vcpu = (effective_backend_rps / 100.0) * be_fw["vcpu_per_100_rps"]
        # API JSON traffic: ~6 KB average payload across active requests (~600x daily users * 30 days)
        be_bw_gb = (daily_users * 30.0 * 12.0 * 6.0) / (1024.0 * 1024.0)
        backend = ComponentBreakdown(
            vcpu=round(be_vcpu, 3),
            ram_gb=round(be_ram, 3),
            disk_gb=round(float(be_fw["disk_gb"]), 2),
            monthly_bandwidth_gb=round(be_bw_gb, 2),
        )

    # 3. Database & High-IOPS Storage calculation
    if spec.include_database or spec.high_io_enabled:
        storage_profiles = benchmarks["storage_profiles"]
        _, write_frac = _parse_rw_ratio(spec.read_write_ratio)

        base_iops = int(max(300, rps * 8)) if spec.include_database else 0
        raw_iops = max(base_iops, spec.target_iops if spec.high_io_enabled else base_iops)
        # Write-heavy workloads require extra IOPS headroom for WAL/compaction
        io_headroom_mult = 1.0 + (write_frac * 0.5) if spec.high_io_enabled else 1.0
        effective_iops = int(math.ceil(raw_iops * io_headroom_mult))

        req_mbps = spec.target_throughput_mbps if spec.high_io_enabled else int(max(50, rps * 0.5))
        rec_storage_tier = _pick_storage_tier(effective_iops, req_mbps, spec.storage_tier, benchmarks)

        if spec.high_io_enabled and rec_storage_tier != spec.storage_tier:
            warnings.append(
                f"{spec.project_name}: Storage tier upgraded from {spec.storage_tier} to {rec_storage_tier} to sustain {effective_iops:,} IOPS / {req_mbps} MB/s."
            )

        tier_prof = storage_profiles[rec_storage_tier]
        raid_mult = max(spec.storage_replication_factor, float(tier_prof["raid_overhead_default"]))

        db_ram = 0.0
        db_vcpu = 0.0
        db_disk = 0.0
        if spec.include_database:
            # Working set ~20% of DB in RAM (capped at 64 GB per node) + connection buffers
            db_ram = min(64.0, max(0.35, resolved_db_gb * 0.20)) + (concurrent_users * 0.002)
            db_vcpu = max(0.25, effective_backend_rps / 220.0)
            db_disk = resolved_db_gb * raid_mult * db_replication_multiplier

        if spec.high_io_enabled:
            db_vcpu += (effective_iops / 45000.0) * (1.0 + write_frac)
            db_ram += max(1.0, req_mbps / 500.0)
            if not spec.include_database:
                db_disk = max(20.0, resolved_db_gb * raid_mult)

        database_io = ComponentBreakdown(
            vcpu=round(db_vcpu, 3),
            ram_gb=round(db_ram, 3),
            disk_gb=round(db_disk, 2),
            iops=effective_iops,
            throughput_mbps=req_mbps,
            recommended_storage_tier=rec_storage_tier,
        )
    else:
        database_io = ComponentBreakdown()

    # 4. GPU calculation
    gpu = _calculate_gpu(spec, benchmarks)

    # 5. Custom / AI-estimated direct resources
    custom = ComponentBreakdown(
        vcpu=round(spec.custom_vcpu, 3),
        ram_gb=round(spec.custom_ram_gb, 3),
        disk_gb=round(spec.custom_disk_gb, 2),
        iops=spec.custom_iops,
        monthly_bandwidth_gb=round(spec.custom_bandwidth_gb, 2),
        gpu_vram_gb=round(spec.custom_gpu_vram_gb, 2),
        gpu_count=1 if spec.custom_gpu_vram_gb > 0 else 0,
    )

    # Subtotal across all subsystems for this project
    subtotal = ComponentBreakdown(
        vcpu=round(frontend.vcpu + backend.vcpu + database_io.vcpu + gpu.vcpu + custom.vcpu, 3),
        ram_gb=round(frontend.ram_gb + backend.ram_gb + database_io.ram_gb + gpu.ram_gb + custom.ram_gb, 3),
        disk_gb=round(frontend.disk_gb + backend.disk_gb + database_io.disk_gb + gpu.disk_gb + custom.disk_gb, 2),
        iops=max(database_io.iops, custom.iops),
        throughput_mbps=database_io.throughput_mbps,
        monthly_bandwidth_gb=round(frontend.monthly_bandwidth_gb + backend.monthly_bandwidth_gb + custom.monthly_bandwidth_gb, 2),
        gpu_vram_gb=round(gpu.gpu_vram_gb + custom.gpu_vram_gb, 2),
        gpu_count=gpu.gpu_count + custom.gpu_count,
        recommended_gpu_model=gpu.recommended_gpu_model,
        recommended_storage_tier=database_io.recommended_storage_tier,
    )

    return ProjectCalculation(
        project_name=spec.project_name,
        effective_daily_users=daily_users,
        effective_concurrent_users=concurrent_users,
        effective_rps=rps,
        frontend=frontend,
        backend=backend,
        database_io=database_io,
        gpu=gpu,
        custom=custom,
        subtotal=subtotal,
        build_ram_spike_gb=build_spike,
        warnings=warnings,
    )


def calculate_server(server_config: ServerConfig, projects: list[ProjectSpec]) -> ServerCalculationResult:
    """Aggregate one or more projects onto a shared server with platform overhead and redundancy."""
    if not projects:
        raise ValueError("At least one project must be provided.")

    benchmarks = load_benchmarks()
    platforms = benchmarks["platforms"]
    plat = platforms.get(server_config.platform, platforms["linux_vps"])

    plat_overhead = ComponentBreakdown(
        vcpu=float(plat["base_vcpu"]),
        ram_gb=float(plat["base_ram_gb"]),
        disk_gb=float(plat["base_disk_gb"]),
    )

    proj_calcs = [calculate_project(p, server_config.db_replication_multiplier) for p in projects]
    all_warnings: list[str] = []
    for pc in proj_calcs:
        all_warnings.extend(pc.warnings)

    sum_vcpu = sum(p.subtotal.vcpu for p in proj_calcs) * float(plat["cpu_overhead_factor"]) + plat_overhead.vcpu
    sum_ram = sum(p.subtotal.ram_gb for p in proj_calcs) + plat_overhead.ram_gb
    max_build_spike = max((p.build_ram_spike_gb for p in proj_calcs), default=0.0)
    if max_build_spike > 0:
        # Ensure RAM covers build spikes if builds run sequentially on the server
        sum_ram = max(sum_ram, sum_ram + max_build_spike * 0.5)

    sum_disk = sum(p.subtotal.disk_gb for p in proj_calcs) + plat_overhead.disk_gb
    sum_iops = sum(p.subtotal.iops for p in proj_calcs)
    sum_mbps = sum(p.subtotal.throughput_mbps for p in proj_calcs)
    sum_bw = sum(p.subtotal.monthly_bandwidth_gb for p in proj_calcs)
    sum_gpu_vram = sum(p.subtotal.gpu_vram_gb for p in proj_calcs)
    sum_gpu_count = sum(p.subtotal.gpu_count for p in proj_calcs)

    gpu_models_used = [p.subtotal.recommended_gpu_model for p in proj_calcs if p.subtotal.recommended_gpu_model]
    rec_gpu_model = gpu_models_used[0] if gpu_models_used else None
    if sum_gpu_vram > 0 and not rec_gpu_model:
        gpu_models = benchmarks["gpu_models"]
        chosen = next((g for g in gpu_models if g["vram_gb"] >= sum_gpu_vram), gpu_models[-1])
        rec_gpu_model = chosen["name"]
        sum_gpu_count = max(sum_gpu_count, math.ceil(sum_gpu_vram / chosen["vram_gb"]))

    rec_storage_tier = _pick_storage_tier(max(300, sum_iops), max(50, sum_mbps), "sata_ssd", benchmarks)

    raw_combined = ComponentBreakdown(
        vcpu=round(sum_vcpu, 2),
        ram_gb=round(sum_ram, 2),
        disk_gb=round(sum_disk, 2),
        iops=sum_iops,
        throughput_mbps=sum_mbps,
        monthly_bandwidth_gb=round(sum_bw, 2),
        gpu_vram_gb=round(sum_gpu_vram, 2),
        gpu_count=sum_gpu_count,
        recommended_gpu_model=rec_gpu_model,
        recommended_storage_tier=rec_storage_tier,
    )

    headroom_mult = 1.0 + (server_config.headroom_percent / 100.0)
    node_count = 1
    if server_config.ha_redundancy == "n_plus_1":
        node_count = 2
    elif server_config.ha_redundancy == "active_active":
        node_count = 2

    rec_vcpu_exact = round(raw_combined.vcpu * headroom_mult, 2)
    rec_ram_exact = round(raw_combined.ram_gb * headroom_mult, 2)
    rec_disk_exact = round(raw_combined.disk_gb * headroom_mult, 2)
    rec_bw_exact = round(raw_combined.monthly_bandwidth_gb * headroom_mult, 2)

    rec_vcpu_int = max(1, int(math.ceil(rec_vcpu_exact)))
    # Round RAM up to sensible server increments (1, 2, 4, 8, 16, ...) or nearest even GB above 4
    if rec_ram_exact <= 1:
        rec_ram_int = 1
    elif rec_ram_exact <= 2:
        rec_ram_int = 2
    elif rec_ram_exact <= 4:
        rec_ram_int = 4
    else:
        rec_ram_int = int(math.ceil(rec_ram_exact / 2.0) * 2)

    rec_disk_int = max(20, int(math.ceil(rec_disk_exact / 10.0) * 10))

    recommended = ComponentBreakdown(
        vcpu=rec_vcpu_exact,
        ram_gb=rec_ram_exact,
        disk_gb=rec_disk_exact,
        iops=int(math.ceil(raw_combined.iops * headroom_mult)),
        throughput_mbps=int(math.ceil(raw_combined.throughput_mbps * headroom_mult)),
        monthly_bandwidth_gb=rec_bw_exact,
        gpu_vram_gb=raw_combined.gpu_vram_gb,
        gpu_count=raw_combined.gpu_count,
        recommended_gpu_model=rec_gpu_model,
        recommended_storage_tier=rec_storage_tier,
    )

    from core.tier_matcher import match_cloud_tiers

    matched_tiers = match_cloud_tiers(
        vcpu=rec_vcpu_int,
        ram_gb=rec_ram_int,
        disk_gb=rec_disk_int,
        iops=recommended.iops,
        bandwidth_gb=recommended.monthly_bandwidth_gb,
        gpu_count=recommended.gpu_count,
        gpu_vram_gb=recommended.gpu_vram_gb,
        node_count=node_count,
    )

    return ServerCalculationResult(
        server_config=server_config,
        platform_overhead=plat_overhead,
        projects=proj_calcs,
        raw_combined=raw_combined,
        recommended=recommended,
        recommended_vcpu_int=rec_vcpu_int,
        recommended_ram_gb_int=rec_ram_int,
        recommended_disk_gb_int=rec_disk_int,
        node_count=node_count,
        recommended_storage_tier=rec_storage_tier,
        recommended_tiers=matched_tiers,
        warnings=all_warnings,
    )
