"""Pydantic data models for ServerResourceCalculator."""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field


class ProjectSpec(BaseModel):
    """Configuration for a single project/workload running on the server."""

    project_name: str = Field(default="Main Project", min_length=1, max_length=120)
    scale_mode: Literal["example", "exact"] = "example"
    scale_example: str = "startup_saas"

    # Exact traffic inputs (used when scale_mode == "exact")
    daily_users: int = Field(default=5000, ge=0)
    concurrent_users: int = Field(default=150, ge=0)
    rps_override: Optional[float] = Field(default=None, ge=0.0)

    # Separate Frontend & Backend stacks
    frontend_package: str = "react_vite_spa"
    offload_static_to_cdn: bool = False
    include_build_spike: bool = False
    backend_framework: str = "fastapi_python"

    # Database & caching
    include_database: bool = True
    db_size_gb: float = Field(default=12.0, ge=0.0)
    cache_hit_ratio: float = Field(default=0.3, ge=0.0, le=0.95)

    # High Read/Write (I/O) workload
    high_io_enabled: bool = False
    target_iops: int = Field(default=5000, ge=0)
    target_throughput_mbps: int = Field(default=250, ge=0)
    read_write_ratio: str = "70/30"
    storage_tier: str = "nvme_gen4"
    storage_replication_factor: float = Field(default=1.0, ge=1.0, le=4.0)

    # GPU-dependent processes
    gpu_enabled: bool = False
    gpu_workload: str = "llm_inference"
    model_billions_params: float = Field(default=7.0, ge=0.1)
    quantization: Literal["fp16", "int8", "int4"] = "int4"
    gpu_concurrent_streams: int = Field(default=4, ge=1)

    # Optional explicit resource requirements (e.g., imported from Gemini RAG for custom servers)
    custom_vcpu: float = Field(default=0.0, ge=0.0)
    custom_ram_gb: float = Field(default=0.0, ge=0.0)
    custom_disk_gb: float = Field(default=0.0, ge=0.0)
    custom_iops: int = Field(default=0, ge=0)
    custom_bandwidth_gb: float = Field(default=0.0, ge=0.0)
    custom_gpu_vram_gb: float = Field(default=0.0, ge=0.0)
    notes: str = ""


class ServerConfig(BaseModel):
    """Server-level platform, redundancy, and headroom configuration."""

    platform: str = "linux_vps"
    headroom_percent: float = Field(default=25.0, ge=0.0, le=200.0)
    ha_redundancy: Literal["none", "n_plus_1", "active_active"] = "none"
    db_replication_multiplier: float = Field(default=1.0, ge=1.0, le=4.0)


class ComponentBreakdown(BaseModel):
    """Resource breakdown for an individual subsystem (Frontend, Backend, DB/IOPS, GPU, Custom)."""

    vcpu: float = 0.0
    ram_gb: float = 0.0
    disk_gb: float = 0.0
    iops: int = 0
    throughput_mbps: int = 0
    monthly_bandwidth_gb: float = 0.0
    gpu_vram_gb: float = 0.0
    gpu_count: int = 0
    recommended_gpu_model: Optional[str] = None
    recommended_storage_tier: Optional[str] = None


class ProjectCalculation(BaseModel):
    """Calculated resources for one project with separate Frontend & Backend breakdown."""

    project_name: str
    effective_daily_users: int
    effective_concurrent_users: int
    effective_rps: float
    frontend: ComponentBreakdown
    backend: ComponentBreakdown
    database_io: ComponentBreakdown
    gpu: ComponentBreakdown
    custom: ComponentBreakdown
    subtotal: ComponentBreakdown
    build_ram_spike_gb: float = 0.0
    warnings: list[str] = Field(default_factory=list)


class TierRecommendation(BaseModel):
    """A matched VPS/cloud or GPU tier recommendation."""

    id: str
    provider: str
    name_en: str
    name_fa: str
    vcpu: int
    ram_gb: int
    disk_gb: int
    max_iops: int
    bandwidth_tb: float
    gpu_count: int
    gpu_vram_gb: int
    gpu_name: Optional[str] = None
    node_count: int = 1
    fit_score: float = 0.0


class ServerCalculationResult(BaseModel):
    """Full server sizing result supporting single or multiple projects."""

    server_config: ServerConfig
    platform_overhead: ComponentBreakdown
    projects: list[ProjectCalculation]
    raw_combined: ComponentBreakdown
    recommended: ComponentBreakdown
    recommended_vcpu_int: int
    recommended_ram_gb_int: int
    recommended_disk_gb_int: int
    node_count: int
    recommended_storage_tier: str
    recommended_tiers: list[TierRecommendation] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class AIEstimate(BaseModel):
    """Structured workload estimate returned by Gemini + local RAG."""

    workload_title: str
    summary: str
    recommended_vcpu: float = Field(ge=0.0)
    recommended_ram_gb: float = Field(ge=0.0)
    recommended_disk_gb: float = Field(ge=0.0)
    recommended_iops: int = Field(default=3000, ge=0)
    recommended_bandwidth_gb: float = Field(default=100.0, ge=0.0)
    gpu_required: bool = False
    recommended_gpu_vram_gb: float = Field(default=0.0, ge=0.0)
    suggested_platform: str = "linux_vps"
    suggested_frontend: str = "none"
    suggested_backend: str = "none"
    assumptions: list[str] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)
    confidence: Literal["high", "medium", "low"] = "medium"
    used_llm: bool = True
    retrieved_sources: list[str] = Field(default_factory=list)
