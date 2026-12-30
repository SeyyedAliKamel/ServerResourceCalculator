"""Dataset loading, Kaggle/Bitbrains trace normalization, and built-in dataset registry."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

from core.config import KAGGLE_DIR, SAMPLE_DATASET_PATH
from core.models import DatasetSummary, MetricStats

TARGET_METRICS = ["cpu_usage_pct", "ram_usage_pct", "disk_io_mbps", "network_mbps"]

COLUMN_ALIASES: dict[str, list[str]] = {
    "timestamp": [
        "timestamp",
        "task_start_time",
        "time",
        "datetime",
        "date",
        "ts",
        "timestamp [ms]",
    ],
    "cpu_usage_pct": [
        "cpu_usage_pct",
        "cpu_utilization (%)",
        "cpu_utilization",
        "cpu usage [%]",
        "cpu_usage",
        "cpu_util_percent",
        "cpu_pct",
        "cpu",
        "avg cpu",
        "cpu_rate",
    ],
    "ram_usage_pct": [
        "ram_usage_pct",
        "memory_utilization",
        "memory_consumption (mb)",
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
        "network_bandwidth_utilization (mbps)",
        "network_throughput_gbps",
        "net_mbps",
        "net_in",
        "network received throughput [kb/s]",
        "network transmitted throughput [kb/s]",
        "network",
        "bandwidth_mbps",
    ],
    "active_requests": [
        "active_requests",
        "number_of_active_users",
        "system_throughput (tasks/sec)",
        "workload_intensity",
        "requests",
        "rps",
        "workload",
        "active_tasks",
        "tasks",
    ],
}

BUILTIN_DATASET_META: dict[str, dict[str, str]] = {
    "bitbrains_vm_1": {
        "filename": "bitbrains_vm_1.csv",
        "name_en": "Kaggle: GWA-Bitbrains VM-1 (fastStorage, 8.6k rows)",
        "name_fa": "کگل: دیتاست واقعی Bitbrains VM-1 (۸۶۳۴ رکورد)",
    },
    "bitbrains_vm_3": {
        "filename": "bitbrains_vm_3.csv",
        "name_en": "Kaggle: GWA-Bitbrains VM-3 (fastStorage, 3.8k rows)",
        "name_fa": "کگل: دیتاست واقعی Bitbrains VM-3 (۳۸۰۰ رکورد)",
    },
    "bitbrains_vm_10": {
        "filename": "bitbrains_vm_10.csv",
        "name_en": "Kaggle: GWA-Bitbrains VM-10 (fastStorage, 16.1k rows)",
        "name_fa": "کگل: دیتاست واقعی Bitbrains VM-10 (۱۶۱۴۰ رکورد)",
    },
    "cloud_workload_dataset": {
        "filename": "cloud_workload_dataset.csv",
        "name_en": "Kaggle: Cloud Workload Dataset (Scheduling & Usage)",
        "name_fa": "کگل: دیتاست بار کاری ابری (Cloud Workload)",
    },
    "sample_cloud_trace": {
        "filename": "sample_cloud_trace.csv",
        "name_en": "Built-in Synthetic Cloud Trace (1.4k rows)",
        "name_fa": "دیتاست نمونه شبیه‌سازی‌شده (۱۴۴۰ رکورد)",
    },
}


def list_builtin_datasets() -> list[dict[str, str]]:
    """Return available built-in and Kaggle datasets present on disk."""
    items: list[dict[str, str]] = []
    for ds_id, meta in BUILTIN_DATASET_META.items():
        path = SAMPLE_DATASET_PATH if ds_id == "sample_cloud_trace" else (KAGGLE_DIR / meta["filename"])
        if path.exists():
            items.append({"id": ds_id, "name_en": meta["name_en"], "name_fa": meta["name_fa"]})
    return items


def _resolve_builtin_path(dataset_id: str) -> Path:
    if dataset_id == "sample_cloud_trace" or dataset_id not in BUILTIN_DATASET_META:
        return SAMPLE_DATASET_PATH
    candidate = KAGGLE_DIR / BUILTIN_DATASET_META[dataset_id]["filename"]
    return candidate if candidate.exists() else SAMPLE_DATASET_PATH


def detect_columns(columns: list[str]) -> dict[str, Optional[str]]:
    """Auto-detect canonical metric columns from common cloud trace headers."""
    lower_map = {str(c).strip().lower(): str(c).strip() for c in columns}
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
    df.columns = [str(c).strip() for c in df.columns]

    if len(df.columns) == 1 and ";" in str(df.columns[0]):
        text_buf = io.StringIO("\n".join([str(df.columns[0])] + df.iloc[:, 0].astype(str).tolist()))
        df = pd.read_csv(text_buf, sep=";")
        df.columns = [str(c).strip() for c in df.columns]

    lower_cols = {c.lower(): c for c in df.columns}
    detected = detect_columns(list(df.columns))
    if column_mapping:
        for k, v in column_mapping.items():
            if v and v in df.columns:
                detected[k] = v

    out = pd.DataFrame(index=df.index)

    # Timestamp formatting (handles ISO strings and Bitbrains Unix epoch seconds)
    ts_col = detected.get("timestamp")
    if ts_col and ts_col in df.columns:
        num_ts = pd.to_numeric(df[ts_col], errors="coerce")
        if num_ts.notna().mean() > 0.8 and num_ts.median() > 1e8:
            unit = "ms" if num_ts.median() > 1e11 else "s"
            dt = pd.to_datetime(num_ts, unit=unit, errors="coerce")
            out["timestamp"] = dt.dt.strftime("%Y-%m-%d %H:%M")
        else:
            out["timestamp"] = df[ts_col].astype(str)
    else:
        out["timestamp"] = [f"t+{i}" for i in range(len(df))]

    # CPU %
    cpu_src = detected.get("cpu_usage_pct")
    if not cpu_src or cpu_src not in df.columns:
        raise ValueError("Dataset must contain a recognizable CPU utilization column.")
    cpu_s = pd.to_numeric(df[cpu_src], errors="coerce")
    if cpu_s.max(skipna=True) <= 1.0:
        cpu_s = cpu_s * 100.0
    out["cpu_usage_pct"] = cpu_s

    # RAM % (Bitbrains provides Memory usage [KB] + Memory capacity provisioned [KB])
    ram_src = detected.get("ram_usage_pct")
    cap_col = lower_cols.get("memory capacity provisioned [kb]")
    if ram_src and ram_src in df.columns:
        ram_s = pd.to_numeric(df[ram_src], errors="coerce")
        if cap_col and "memory usage [kb]" in ram_src.lower():
            cap_s = pd.to_numeric(df[cap_col], errors="coerce").replace(0, np.nan)
            ram_s = (ram_s / cap_s) * 100.0
        elif ram_s.max(skipna=True) > 100.0:
            max_val = float(ram_s.max(skipna=True) or 1.0)
            ram_s = (ram_s / max_val) * 90.0
        out["ram_usage_pct"] = ram_s
    else:
        out["ram_usage_pct"] = np.nan

    # Disk I/O MB/s (combine Bitbrains read + write KB/s when both exist)
    dr_col = lower_cols.get("disk read throughput [kb/s]")
    dw_col = lower_cols.get("disk write throughput [kb/s]")
    if dr_col and dw_col:
        out["disk_io_mbps"] = (
            pd.to_numeric(df[dr_col], errors="coerce").fillna(0.0)
            + pd.to_numeric(df[dw_col], errors="coerce").fillna(0.0)
        ) / 1024.0
        detected["disk_io_mbps"] = f"{dr_col} + {dw_col}"
    else:
        disk_src = detected.get("disk_io_mbps")
        if disk_src and disk_src in df.columns:
            ds = pd.to_numeric(df[disk_src], errors="coerce")
            out["disk_io_mbps"] = ds / 1024.0 if "[kb/s]" in disk_src.lower() else ds
        else:
            out["disk_io_mbps"] = np.nan

    # Network Mbps (combine Bitbrains Rx + Tx KB/s when both exist)
    nr_col = lower_cols.get("network received throughput [kb/s]")
    nt_col = lower_cols.get("network transmitted throughput [kb/s]")
    if nr_col and nt_col:
        out["network_mbps"] = (
            (
                pd.to_numeric(df[nr_col], errors="coerce").fillna(0.0)
                + pd.to_numeric(df[nt_col], errors="coerce").fillna(0.0)
            )
            * 8.0
            / 1024.0
        )
        detected["network_mbps"] = f"{nr_col} + {nt_col}"
    else:
        net_src = detected.get("network_mbps")
        if net_src and net_src in df.columns:
            ns = pd.to_numeric(df[net_src], errors="coerce")
            if "[kb/s]" in net_src.lower():
                ns = ns * 8.0 / 1024.0
            elif "gbps" in net_src.lower():
                ns = ns * 1000.0
            out["network_mbps"] = ns
        else:
            out["network_mbps"] = np.nan

    # Active requests / workload proxy
    req_src = detected.get("active_requests")
    if req_src and req_src in df.columns:
        out["active_requests"] = pd.to_numeric(df[req_src], errors="coerce")
    else:
        out["active_requests"] = np.nan

    # Clean missing values cleanly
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

    return out.reset_index(drop=True), detected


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


def load_builtin_dataset(dataset_id: str = "bitbrains_vm_1") -> tuple[pd.DataFrame, DatasetSummary]:
    """Load one of the built-in or downloaded Kaggle datasets."""
    path = _resolve_builtin_path(dataset_id)
    content = path.read_bytes()
    return parse_csv_bytes(content, path.name)


def load_sample_dataset() -> tuple[pd.DataFrame, DatasetSummary]:
    """Load default dataset (Kaggle Bitbrains VM-1 if present, else synthetic sample)."""
    return load_builtin_dataset("bitbrains_vm_1")


def parse_csv_bytes(
    content: bytes,
    filename: str,
    column_mapping: dict[str, Optional[str]] | None = None,
) -> tuple[pd.DataFrame, DatasetSummary]:
    """Parse an uploaded CSV file (comma or semicolon delimited) into normalized telemetry."""
    text = content.decode("utf-8", errors="replace")
    sample_head = text[:2048]
    sep = ";" if sample_head.count(";") > sample_head.count(",") else ","
    raw = pd.read_csv(io.StringIO(text), sep=sep)
    norm, detected = normalize_dataframe(raw, column_mapping=column_mapping)
    summary = summarize_dataset(norm, filename, [str(c).strip() for c in raw.columns], detected)
    return norm, summary
