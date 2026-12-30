"""Dataset loading, trace alias auto-detection, and normalization for cloud telemetry CSVs."""

from __future__ import annotations

import io
from typing import Optional

import numpy as np
import pandas as pd

from core.config import SAMPLE_DATASET_PATH
from core.models import DatasetSummary, MetricStats

TARGET_METRICS = ["cpu_usage_pct", "ram_usage_pct", "disk_io_mbps", "network_mbps"]
ALL_INTERNAL_COLS = ["timestamp", *TARGET_METRICS, "active_requests"]

COLUMN_ALIASES: dict[str, list[str]] = {
    "timestamp": ["timestamp", "time", "datetime", "date", "ts", "timestamp [ms]"],
    "cpu_usage_pct": [
        "cpu_usage_pct",
        "cpu_usage",
        "cpu_util_percent",
        "cpu usage [%]",
        "cpu_pct",
        "cpu",
        "avg cpu",
        "cpu_rate",
    ],
    "ram_usage_pct": [
        "ram_usage_pct",
        "mem_usage_pct",
        "mem_util_percent",
        "memory usage [%]",
        "memory usage [kb]",
        "ram_pct",
        "memory",
        "ram",
        "canonical_memory_usage",
    ],
    "disk_io_mbps": [
        "disk_io_mbps",
        "disk_io",
        "disk_io_percent",
        "disk write throughput [kb/s]",
        "disk read throughput [kb/s]",
        "disk",
        "iops_mbps",
    ],
    "network_mbps": [
        "network_mbps",
        "net_mbps",
        "net_in",
        "network received throughput [kb/s]",
        "network transmitted throughput [kb/s]",
        "network",
        "bandwidth_mbps",
    ],
    "active_requests": [
        "active_requests",
        "requests",
        "rps",
        "workload",
        "active_tasks",
        "tasks",
    ],
}


def detect_columns(columns: list[str]) -> dict[str, Optional[str]]:
    """Auto-detect canonical metric columns from common cloud trace headers."""
    lower_map = {c.strip().lower(): c for c in columns}
    detected: dict[str, Optional[str]] = {}
    for canonical, aliases in COLUMN_ALIASES.items():
        match: Optional[str] = None
        for alias in aliases:
            if alias in lower_map:
                match = lower_map[alias]
                break
        if not match:
            for col_lower, orig in lower_map.items():
                if canonical.split("_")[0] in col_lower:
                    match = orig
                    break
        detected[canonical] = match
    return detected


def normalize_dataframe(
    raw_df: pd.DataFrame,
    column_mapping: dict[str, Optional[str]] | None = None,
) -> tuple[pd.DataFrame, dict[str, Optional[str]]]:
    """Normalize any cloud trace DataFrame into standard numeric telemetry columns."""
    df = raw_df.copy()
    # Handle semicolon-delimited Bitbrains files gracefully if parsed as 1 column
    if len(df.columns) == 1 and ";" in str(df.columns[0]):
        text_buf = io.StringIO("\n".join([str(df.columns[0])] + df.iloc[:, 0].astype(str).tolist()))
        df = pd.read_csv(text_buf, sep=";")

    detected = detect_columns(list(df.columns))
    if column_mapping:
        for k, v in column_mapping.items():
            if v and v in df.columns:
                detected[k] = v

    out = pd.DataFrame(index=df.index)

    ts_col = detected.get("timestamp")
    if ts_col and ts_col in df.columns:
        out["timestamp"] = df[ts_col].astype(str)
    else:
        out["timestamp"] = [f"t+{i}" for i in range(len(df))]

    for col in [*TARGET_METRICS, "active_requests"]:
        src = detected.get(col)
        if src and src in df.columns:
            series = pd.to_numeric(df[src], errors="coerce")
            # Convert Bitbrains KB/s to MB/s if header specifies KB/s
            if "[kb/s]" in src.lower():
                series = series / 1024.0
            # Normalize raw KB memory to pseudo-% if values exceed 100
            if col == "ram_usage_pct" and series.max(skipna=True) > 100.0:
                max_val = float(series.max(skipna=True) or 1.0)
                series = (series / max_val) * 90.0
            if col == "cpu_usage_pct" and series.max(skipna=True) <= 1.0:
                series = series * 100.0
            out[col] = series
        else:
            out[col] = np.nan

    # Fill missing secondary columns cleanly if a trace only supplies CPU or CPU+RAM
    if out["cpu_usage_pct"].isna().all():
        raise ValueError("Dataset must contain at least a recognizable CPU utilization column.")

    out["cpu_usage_pct"] = out["cpu_usage_pct"].interpolate().bfill().ffill().clip(0.0, 100.0)
    if out["ram_usage_pct"].isna().all():
        out["ram_usage_pct"] = (25.0 + 0.55 * out["cpu_usage_pct"]).clip(5.0, 99.0)
    else:
        out["ram_usage_pct"] = out["ram_usage_pct"].interpolate().bfill().ffill().clip(0.0, 100.0)

    if out["disk_io_mbps"].isna().all():
        out["disk_io_mbps"] = (20.0 + 2.1 * out["cpu_usage_pct"]).clip(1.0, 1000.0)
    else:
        out["disk_io_mbps"] = out["disk_io_mbps"].interpolate().bfill().ffill().clip(lower=0.0)

    if out["network_mbps"].isna().all():
        out["network_mbps"] = (30.0 + 4.5 * out["cpu_usage_pct"]).clip(1.0, 2000.0)
    else:
        out["network_mbps"] = out["network_mbps"].interpolate().bfill().ffill().clip(lower=0.0)

    if out["active_requests"].isna().all():
        out["active_requests"] = (out["cpu_usage_pct"] * 8.5).round(1)
    else:
        out["active_requests"] = out["active_requests"].interpolate().bfill().ffill().clip(lower=0.0)

    out = out.reset_index(drop=True)
    return out, detected


def summarize_dataset(df: pd.DataFrame, name: str, raw_columns: list[str], detected: dict[str, Optional[str]]) -> DatasetSummary:
    """Build DatasetSummary with descriptive statistics and downsampled preview series."""
    stats: dict[str, MetricStats] = {}
    for col in [*TARGET_METRICS, "active_requests"]:
        s = df[col]
        stats[col] = MetricStats(
            min=round(float(s.min()), 2),
            mean=round(float(s.mean()), 2),
            max=round(float(s.max()), 2),
            std=round(float(s.std(ddof=0)), 2),
        )

    # Downsample to <= 240 points for snappy frontend rendering
    step = max(1, len(df) // 240)
    preview = df.iloc[::step]
    return DatasetSummary(
        dataset_name=name,
        row_count=len(df),
        raw_columns=raw_columns,
        detected_mapping=detected,
        stats=stats,
        preview_timestamps=preview["timestamp"].astype(str).tolist(),
        preview_series={col: [round(float(v), 2) for v in preview[col].tolist()] for col in TARGET_METRICS},
    )


def load_sample_dataset() -> tuple[pd.DataFrame, DatasetSummary]:
    """Load the built-in sample cloud telemetry trace."""
    raw = pd.read_csv(SAMPLE_DATASET_PATH)
    norm, detected = normalize_dataframe(raw)
    summary = summarize_dataset(norm, "sample_cloud_trace.csv", list(raw.columns), detected)
    return norm, summary


def parse_csv_bytes(
    content: bytes,
    filename: str,
    column_mapping: dict[str, Optional[str]] | None = None,
) -> tuple[pd.DataFrame, DatasetSummary]:
    """Parse an uploaded CSV file (comma or semicolon delimited) into normalized telemetry."""
    text = content.decode("utf-8", errors="replace")
    # Try automatic delimiter sniffing for Bitbrains (;) vs standard (,)
    sample_head = text[:2048]
    sep = ";" if sample_head.count(";") > sample_head.count(",") else ","
    raw = pd.read_csv(io.StringIO(text), sep=sep)
    norm, detected = normalize_dataframe(raw, column_mapping=column_mapping)
    summary = summarize_dataset(norm, filename, list(raw.columns), detected)
    return norm, summary
