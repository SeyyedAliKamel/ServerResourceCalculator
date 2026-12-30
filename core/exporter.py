"""Export server sizing results to JSON or Markdown."""

from __future__ import annotations

from core.models import ServerCalculationResult


def export_json(result: ServerCalculationResult) -> str:
    """Return formatted JSON string for a calculation result."""
    return result.model_dump_json(indent=2)


def export_markdown(result: ServerCalculationResult, lang: str = "en") -> str:
    """Generate a clean Markdown report in English or Persian."""
    is_fa = lang == "fa"
    lines: list[str] = []

    if is_fa:
        lines.append("# گزارش محاسبه منابع سرور")
        lines.append("")
        lines.append(f"- **پلتفرم:** `{result.server_config.platform}`")
        lines.append(f"- **ضریب اطمینان (Headroom):** `+{result.server_config.headroom_percent}%`")
        lines.append(f"- **افزونگی (HA):** `{result.server_config.ha_redundancy}` (تعداد نود: {result.node_count})")
        lines.append("")
        lines.append("## مشخصات پیشنهادی نهایی (به ازای هر نود)")
        lines.append(f"- **vCPU:** {result.recommended_vcpu_int} هسته (دقیق: {result.recommended.vcpu})")
        lines.append(f"- **RAM:** {result.recommended_ram_gb_int} GB (دقیق: {result.recommended.ram_gb} GB)")
        lines.append(f"- **فضای دیسک:** {result.recommended_disk_gb_int} GB ({result.recommended_storage_tier})")
        lines.append(f"- **IOPS مورد نیاز:** {result.recommended.iops:,}")
        lines.append(f"- **پهنای باند ماهانه:** {result.recommended.monthly_bandwidth_gb:,.1f} GB")
        if result.recommended.gpu_vram_gb > 0:
            lines.append(
                f"- **GPU:** {result.recommended.gpu_count}x {result.recommended.recommended_gpu_model or 'GPU'} "
                f"(VRAM مورد نیاز: {result.recommended.gpu_vram_gb} GB)"
            )
    else:
        lines.append("# Server Resource Sizing Report")
        lines.append("")
        lines.append(f"- **Platform:** `{result.server_config.platform}`")
        lines.append(f"- **Headroom Buffer:** `+{result.server_config.headroom_percent}%`")
        lines.append(f"- **HA Redundancy:** `{result.server_config.ha_redundancy}` (Nodes: {result.node_count})")
        lines.append("")
        lines.append("## Recommended Specifications (Per Node)")
        lines.append(f"- **vCPU:** {result.recommended_vcpu_int} cores (exact: {result.recommended.vcpu})")
        lines.append(f"- **RAM:** {result.recommended_ram_gb_int} GB (exact: {result.recommended.ram_gb} GB)")
        lines.append(f"- **Storage:** {result.recommended_disk_gb_int} GB ({result.recommended_storage_tier})")
        lines.append(f"- **Target IOPS:** {result.recommended.iops:,}")
        lines.append(f"- **Monthly Bandwidth:** {result.recommended.monthly_bandwidth_gb:,.1f} GB")
        if result.recommended.gpu_vram_gb > 0:
            lines.append(
                f"- **GPU:** {result.recommended.gpu_count}x {result.recommended.recommended_gpu_model or 'GPU'} "
                f"(Required VRAM: {result.recommended.gpu_vram_gb} GB)"
            )

    lines.append("")
    lines.append("## Project Breakdown (Frontend vs. Backend)" if not is_fa else "## تفکیک پروژه‌ها (فرانت‌اند و بک‌اند)")
    for proj in result.projects:
        lines.append(f"### {proj.project_name}")
        lines.append(
            f"- Users: {proj.effective_daily_users:,}/day ({proj.effective_concurrent_users:,} concurrent, {proj.effective_rps} RPS)"
            if not is_fa
            else f"- کاربران: {proj.effective_daily_users:,} روزانه ({proj.effective_concurrent_users:,} همزمان، {proj.effective_rps} RPS)"
        )
        lines.append(
            f"  - **Frontend:** {proj.frontend.vcpu} vCPU | {proj.frontend.ram_gb} GB RAM | {proj.frontend.disk_gb} GB Disk | {proj.frontend.monthly_bandwidth_gb} GB BW"
        )
        lines.append(
            f"  - **Backend:** {proj.backend.vcpu} vCPU | {proj.backend.ram_gb} GB RAM | {proj.backend.disk_gb} GB Disk | {proj.backend.monthly_bandwidth_gb} GB BW"
        )
        lines.append(
            f"  - **Database & I/O:** {proj.database_io.vcpu} vCPU | {proj.database_io.ram_gb} GB RAM | {proj.database_io.disk_gb} GB Disk | {proj.database_io.iops:,} IOPS"
        )
        if proj.gpu.gpu_vram_gb > 0:
            lines.append(
                f"  - **GPU:** {proj.gpu.gpu_count}x {proj.gpu.recommended_gpu_model} ({proj.gpu.gpu_vram_gb} GB VRAM) + {proj.gpu.ram_gb} GB Host RAM"
            )
        if proj.custom.vcpu > 0 or proj.custom.ram_gb > 0:
            lines.append(
                f"  - **Custom / AI:** {proj.custom.vcpu} vCPU | {proj.custom.ram_gb} GB RAM | {proj.custom.disk_gb} GB Disk"
            )

    if result.recommended_tiers:
        lines.append("")
        lines.append("## Suggested Cloud / VPS Tiers" if not is_fa else "## پلن‌های ابری / VPS پیشنهادی")
        for tier in result.recommended_tiers:
            name = tier.name_fa if is_fa else tier.name_en
            lines.append(
                f"- **{name}** — {tier.node_count}x node(s) | {tier.vcpu} vCPU / {tier.ram_gb} GB RAM / {tier.disk_gb} GB"
            )

    if result.warnings:
        lines.append("")
        lines.append("## Notes & Warnings" if not is_fa else "## نکات و هشدارها")
        for w in result.warnings:
            lines.append(f"- {w}")

    return "\n".join(lines)
