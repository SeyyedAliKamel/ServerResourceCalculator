"""Unit tests for core calculator, separate Frontend/Backend math, multi-project aggregation, and tiers."""

from core.calculator import calculate_project, calculate_server
from core.exporter import export_json, export_markdown
from core.models import ProjectSpec, ServerConfig


def test_separate_frontend_and_backend_breakdown():
    spa_spec = ProjectSpec(
        project_name="SPA App",
        scale_mode="example",
        scale_example="medium_ecommerce",
        frontend_package="react_vite_spa",
        backend_framework="go_gin",
        include_database=True,
    )
    ssr_spec = ProjectSpec(
        project_name="SSR App",
        scale_mode="example",
        scale_example="medium_ecommerce",
        frontend_package="nextjs_ssr",
        backend_framework="go_gin",
        include_database=True,
    )

    spa_res = calculate_project(spa_spec)
    ssr_res = calculate_project(ssr_spec)

    # Next.js SSR should need significantly more frontend RAM & CPU than React SPA
    assert ssr_res.frontend.ram_gb > spa_res.frontend.ram_gb * 3
    assert ssr_res.frontend.vcpu > spa_res.frontend.vcpu * 3
    # Backend should remain identical since Go backend & traffic are the same
    assert ssr_res.backend.vcpu == spa_res.backend.vcpu
    assert ssr_res.backend.ram_gb == spa_res.backend.ram_gb


def test_cdn_offload_reduces_static_frontend_bandwidth():
    no_cdn = ProjectSpec(
        scale_mode="example",
        scale_example="medium_ecommerce",
        frontend_package="react_vite_spa",
        offload_static_to_cdn=False,
    )
    with_cdn = ProjectSpec(
        scale_mode="example",
        scale_example="medium_ecommerce",
        frontend_package="react_vite_spa",
        offload_static_to_cdn=True,
    )

    res_no_cdn = calculate_project(no_cdn)
    res_cdn = calculate_project(with_cdn)
    assert res_cdn.frontend.monthly_bandwidth_gb < res_no_cdn.frontend.monthly_bandwidth_gb * 0.25


def test_high_io_upgrades_storage_tier_and_adds_warning():
    spec = ProjectSpec(
        project_name="Telemetry DB",
        scale_mode="exact",
        daily_users=10000,
        concurrent_users=300,
        frontend_package="none",
        backend_framework="go_gin",
        high_io_enabled=True,
        target_iops=80000,
        target_throughput_mbps=2000,
        read_write_ratio="30/70",
        storage_tier="hdd",
    )
    res = calculate_project(spec)
    assert res.database_io.recommended_storage_tier in ("nvme_gen4", "nvme_raid10")
    assert len(res.warnings) == 1


def test_gpu_llm_sizing_and_tier_matching():
    spec = ProjectSpec(
        project_name="LLM API",
        scale_mode="example",
        scale_example="startup_saas",
        frontend_package="none",
        backend_framework="pytorch_vllm",
        gpu_enabled=True,
        gpu_workload="llm_inference",
        model_billions_params=14.0,
        quantization="int4",
        gpu_concurrent_streams=8,
    )
    result = calculate_server(ServerConfig(platform="docker_compose", headroom_percent=20.0), [spec])
    assert result.recommended.gpu_vram_gb > 12.0
    assert result.recommended.gpu_count >= 1
    assert result.recommended_tiers
    assert all(t.gpu_count >= 1 for t in result.recommended_tiers)


def test_multi_project_aggregation_shares_platform_overhead_once():
    p1 = ProjectSpec(
        project_name="Marketing Site",
        scale_mode="example",
        scale_example="portfolio",
        frontend_package="nextjs_ssr",
        backend_framework="none",
        include_database=False,
    )
    p2 = ProjectSpec(
        project_name="Core API",
        scale_mode="example",
        scale_example="startup_saas",
        frontend_package="none",
        backend_framework="fastapi_python",
        include_database=True,
    )
    server_cfg = ServerConfig(platform="kubernetes", headroom_percent=20.0, ha_redundancy="n_plus_1")

    res_single_1 = calculate_server(server_cfg, [p1])
    res_single_2 = calculate_server(server_cfg, [p2])
    res_combined = calculate_server(server_cfg, [p1, p2])

    assert len(res_combined.projects) == 2
    assert res_combined.node_count == 2
    # Shared Kubernetes platform overhead (2.5 GB RAM) should not be double-counted
    assert res_combined.raw_combined.ram_gb < (res_single_1.raw_combined.ram_gb + res_single_2.raw_combined.ram_gb)

    md_en = export_markdown(res_combined, lang="en")
    md_fa = export_markdown(res_combined, lang="fa")
    js = export_json(res_combined)
    assert "Marketing Site" in md_en and "Core API" in md_en
    assert "گزارش محاسبه منابع سرور" in md_fa
    assert '"projects"' in js
