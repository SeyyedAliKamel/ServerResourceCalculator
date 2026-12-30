"""Export ML evaluation metrics, feature importances, and forecasts to JSON or Markdown."""

from __future__ import annotations

import json
from typing import Optional

from core.models import DatasetSummary, LivePredictionResult, TrainResult


def export_experiment_json(
    dataset: DatasetSummary,
    train_result: Optional[TrainResult] = None,
    live_prediction: Optional[LivePredictionResult] = None,
) -> str:
    """Serialize active dataset summary, training comparison, and live forecast to JSON."""
    payload = {
        "dataset": dataset.model_dump(),
        "training_comparison": train_result.model_dump() if train_result else None,
        "live_prediction": live_prediction.model_dump() if live_prediction else None,
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def export_experiment_markdown(
    dataset: DatasetSummary,
    train_result: Optional[TrainResult] = None,
    live_prediction: Optional[LivePredictionResult] = None,
    lang: str = "en",
) -> str:
    """Generate a bilingual Markdown report for ML cloud resource consumption experiments."""
    is_fa = lang == "fa"
    lines: list[str] = []

    if is_fa:
        lines.append("# گزارش پیش‌بینی مصرف منابع پردازشی در محیط‌های ابری (یادگیری ماشین)")
        lines.append("")
        lines.append(f"- **نام دیتاست:** `{dataset.dataset_name}` ({dataset.row_count:,} رکورد)")
    else:
        lines.append("# Cloud Resource Consumption Prediction Report (ML)")
        lines.append("")
        lines.append(f"- **Dataset:** `{dataset.dataset_name}` ({dataset.row_count:,} rows)")

    if train_result:
        lines.append("")
        if is_fa:
            lines.append("## مقایسه مدل‌های یادگیری ماشین")
            lines.append(f"- **متغیر هدف:** `{train_result.target_metric}` | **افق پیش‌بینی:** `{train_result.forecast_horizon}` گام")
            lines.append(f"- **داده‌های آموزش / آزمون:** `{train_result.train_rows}` / `{train_result.test_rows}`")
            lines.append(f"- **بهترین مدل:** `{train_result.best_model_id}`")
            lines.append("")
            lines.append("| مدل | MAE | RMSE | R² | MAPE (%) | زمان آموزش (ms) |")
        else:
            lines.append("## ML Model Comparison")
            lines.append(f"- **Target Metric:** `{train_result.target_metric}` | **Horizon:** `{train_result.forecast_horizon}` step(s)")
            lines.append(f"- **Train / Test Rows:** `{train_result.train_rows}` / `{train_result.test_rows}`")
            lines.append(f"- **Best Model:** `{train_result.best_model_id}`")
            lines.append("")
            lines.append("| Model | MAE | RMSE | R² | MAPE (%) | Train Time (ms) |")
        lines.append("|---|---:|---:|---:|---:|---:|")
        for m in train_result.models:
            label = m.name_fa if is_fa else m.name_en
            star = " ★" if m.is_best else ""
            lines.append(f"| {label}{star} | {m.mae} | {m.rmse} | {m.r2} | {m.mape}% | {m.train_time_ms} |")

        if train_result.feature_importances:
            lines.append("")
            lines.append("## مهم‌ترین ویژگی‌ها" if is_fa else "## Top Feature Importances")
            for fi in train_result.feature_importances[:8]:
                lines.append(f"- `{fi.feature}`: `{round(fi.importance * 100, 1)}%`")

    if live_prediction:
        lines.append("")
        lines.append("## پیش‌بینی زنده منابع" if is_fa else "## Live Resource Forecast")
        lines.append(f"- **Model:** `{live_prediction.model_used}` | **Status:** `{live_prediction.scaling_status}`")
        lines.append(f"- **CPU:** `{live_prediction.predicted_cpu_pct}%`")
        lines.append(f"- **RAM:** `{live_prediction.predicted_ram_pct}%`")
        lines.append(f"- **Disk I/O:** `{live_prediction.predicted_disk_io_mbps} MB/s`")
        lines.append(f"- **Network:** `{live_prediction.predicted_network_mbps} Mbps`")
        lines.append(f"- **Note:** {live_prediction.recommendation_fa if is_fa else live_prediction.recommendation_en}")

    return "\n".join(lines)
