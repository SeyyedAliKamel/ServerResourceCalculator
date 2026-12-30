"""Cloud and VPS tier matcher based on calculated server requirements."""

from __future__ import annotations

from core.config import load_cloud_tiers
from core.models import TierRecommendation


def match_cloud_tiers(
    vcpu: int,
    ram_gb: int,
    disk_gb: int,
    iops: int,
    bandwidth_gb: float,
    gpu_count: int = 0,
    gpu_vram_gb: float = 0.0,
    node_count: int = 1,
    top_k: int = 3,
) -> list[TierRecommendation]:
    """Return top matching VPS/cloud or GPU tiers sorted by suitability fit."""
    tiers = load_cloud_tiers()
    bw_tb = bandwidth_gb / 1024.0
    need_gpu = gpu_count > 0 or gpu_vram_gb > 0

    candidates: list[TierRecommendation] = []
    for tier in tiers:
        tier_has_gpu = tier["gpu_count"] > 0
        if need_gpu and not tier_has_gpu:
            continue
        if not need_gpu and tier_has_gpu:
            continue

        meets_cpu = tier["vcpu"] >= vcpu
        meets_ram = tier["ram_gb"] >= ram_gb
        meets_disk = tier["disk_gb"] >= disk_gb
        meets_iops = tier["max_iops"] >= iops
        meets_bw = tier["bandwidth_tb"] >= bw_tb
        meets_gpu = (not need_gpu) or (tier["gpu_vram_gb"] >= gpu_vram_gb and tier["gpu_count"] >= gpu_count)

        if meets_cpu and meets_ram and meets_disk and meets_iops and meets_bw and meets_gpu:
            # Lower over-provisioning and lower cost give better fit score
            cpu_ratio = tier["vcpu"] / max(1, vcpu)
            ram_ratio = tier["ram_gb"] / max(1, ram_gb)
            fit_score = round(100.0 / (cpu_ratio + ram_ratio), 2)
            candidates.append(
                TierRecommendation(
                    **tier,
                    node_count=node_count,
                    fit_score=fit_score,
                )
            )

    if candidates:
        candidates.sort(key=lambda t: (-t.fit_score, t.vcpu, t.ram_gb))
        return candidates[:top_k]

    # Fallback: return the highest-capacity matching category tier if requirements exceed presets
    pool = [t for t in tiers if (t["gpu_count"] > 0) == need_gpu] or tiers
    best = max(pool, key=lambda t: (t["gpu_vram_gb"], t["ram_gb"], t["vcpu"]))
    return [
        TierRecommendation(
            **best,
            node_count=node_count,
            fit_score=10.0,
        )
    ]
