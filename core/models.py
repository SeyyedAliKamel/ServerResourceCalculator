"""Pydantic schemas for Cloud Resource Consumption Prediction."""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field


class MetricStats(BaseModel):
    """Summary statistics for one telemetry column."""

    min: float
    mean: float
    max: float
    std: float


class DatasetSummary(BaseModel):
    """Metadata and preview series for the active cloud telemetry dataset."""

    dataset_name: str
    row_count: int
    raw_columns: list[str]
    detected_mapping: dict[str, Optional[str]]
    stats: dict[str, MetricStats]
    preview_timestamps: list[str]
    preview_series: dict[str, list[float]]


class TrainRequest(BaseModel):
    """Parameters for training and comparing ML models."""

    target_metric: Literal["cpu_usage_pct", "ram_usage_pct", "disk_io_mbps", "network_mbps"] = "cpu_usage_pct"
    forecast_horizon: int = Field(default=1, ge=1, le=24)
    train_ratio: float = Field(default=0.8, ge=0.5, le=0.95)
    lags: list[int] = Field(default_factory=lambda: [1, 2, 3, 6])


class ModelMetrics(BaseModel):
    """Evaluation metrics for a single trained ML model."""

    model_id: str
    name_en: str
    name_fa: str
    mae: float
    rmse: float
    r2: float
    mape: float
    train_time_ms: float
    is_best: bool = False


class FeatureImportanceItem(BaseModel):
    """Normalized feature importance score."""

    feature: str
    importance: float


class TrainResult(BaseModel):
    """Full training comparison result with test-set predictions and feature importances."""

    dataset_name: str
    target_metric: str
    forecast_horizon: int
    train_rows: int
    test_rows: int
    best_model_id: str
    models: list[ModelMetrics]
    test_timestamps: list[str]
    actual_series: list[float]
    predicted_series_by_model: dict[str, list[float]]
    feature_importances: list[FeatureImportanceItem]


class LivePredictRequest(BaseModel):
    """Current telemetry inputs for forecasting next-horizon resource consumption."""

    cpu_usage_pct: float = Field(default=48.0, ge=0.0, le=100.0)
    ram_usage_pct: float = Field(default=56.0, ge=0.0, le=100.0)
    disk_io_mbps: float = Field(default=140.0, ge=0.0)
    network_mbps: float = Field(default=280.0, ge=0.0)
    active_requests: float = Field(default=420.0, ge=0.0)
    hour_of_day: int = Field(default=14, ge=0, le=23)
    cpu_trend_delta: float = Field(default=3.0, ge=-50.0, le=50.0)
    ram_trend_delta: float = Field(default=1.5, ge=-50.0, le=50.0)
    forecast_horizon: int = Field(default=1, ge=1, le=24)
    model_id: Literal["ridge", "random_forest", "hist_gb"] = "hist_gb"


class LivePredictionResult(BaseModel):
    """Predicted resource utilization and auto-scaling recommendation."""

    model_used: str
    forecast_horizon: int
    predicted_cpu_pct: float
    predicted_ram_pct: float
    predicted_disk_io_mbps: float
    predicted_network_mbps: float
    scaling_status: Literal["overload", "healthy", "underutilized"]
    bottleneck_resource: Optional[str] = None
    recommendation_en: str
    recommendation_fa: str


class AIAdvice(BaseModel):
    """Structured explanation/advice returned by Gemini + local RAG."""

    title: str
    summary: str
    scaling_action: str
    key_drivers: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    retrieved_sources: list[str] = Field(default_factory=list)
    used_llm: bool = True
