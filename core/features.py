"""Time-series feature engineering (lags, rolling windows, trends, cyclical hour)."""

from __future__ import annotations

import math
from typing import Iterable

import numpy as np
import pandas as pd

TELEMETRY_COLS = ["cpu_usage_pct", "ram_usage_pct", "disk_io_mbps", "network_mbps", "active_requests"]


def _extract_hours(timestamps: pd.Series) -> np.ndarray:
    """Extract fractional hour-of-day [0, 24) from timestamps or fallback to 5-min index."""
    num_ts = pd.to_numeric(timestamps, errors="coerce")
    if num_ts.notna().mean() > 0.8 and num_ts.median() > 1e8:
        unit = "ms" if num_ts.median() > 1e11 else "s"
        parsed = pd.to_datetime(num_ts, unit=unit, errors="coerce")
    else:
        parsed = pd.to_datetime(timestamps, errors="coerce")
    if parsed.notna().mean() > 0.6:
        hours = parsed.dt.hour.fillna(0).to_numpy(dtype=float) + parsed.dt.minute.fillna(0).to_numpy(dtype=float) / 60.0
        return hours
    # Fallback: assume 5-minute intervals when timestamps are integer steps
    idx = np.arange(len(timestamps), dtype=float)
    return (idx * 5.0 / 60.0) % 24.0


def build_feature_frame(
    df: pd.DataFrame,
    lags: Iterable[int] = (1, 2, 3, 6),
) -> pd.DataFrame:
    """Construct tabular lag, rolling, delta, and cyclical features for every timestamp row."""
    lags_list = sorted({int(k) for k in lags if int(k) >= 1})
    feat = pd.DataFrame(index=df.index)

    for col in TELEMETRY_COLS:
        s = df[col].astype(float)
        feat[col] = s
        for k in lags_list:
            feat[f"{col}_lag_{k}"] = s.shift(k)
        feat[f"{col}_roll_mean_5"] = s.rolling(window=5, min_periods=1).mean()
        feat[f"{col}_roll_std_5"] = s.rolling(window=5, min_periods=1).std(ddof=0).fillna(0.0)
        feat[f"{col}_delta_1"] = s.diff(1).fillna(0.0)

    hours = _extract_hours(df["timestamp"])
    feat["hour_sin"] = np.sin(2.0 * math.pi * hours / 24.0)
    feat["hour_cos"] = np.cos(2.0 * math.pi * hours / 24.0)
    return feat


def build_supervised_dataset(
    df: pd.DataFrame,
    target_col: str,
    horizon: int = 1,
    lags: Iterable[int] = (1, 2, 3, 6),
) -> tuple[pd.DataFrame, pd.Series, list[str], list[str]]:
    """Build leakage-free supervised (X, y) for predicting target_col `horizon` steps ahead."""
    feat = build_feature_frame(df, lags=lags)
    y = df[target_col].astype(float).shift(-horizon)

    valid_mask = feat.notna().all(axis=1) & y.notna()
    X_clean = feat.loc[valid_mask].reset_index(drop=True)
    y_clean = y.loc[valid_mask].reset_index(drop=True)
    ts_clean = df.loc[valid_mask, "timestamp"].astype(str).tolist()
    return X_clean, y_clean, list(X_clean.columns), ts_clean


def build_single_feature_vector(
    feature_names: list[str],
    cpu_usage_pct: float,
    ram_usage_pct: float,
    disk_io_mbps: float,
    network_mbps: float,
    active_requests: float,
    hour_of_day: int,
    cpu_trend_delta: float,
    ram_trend_delta: float,
) -> pd.DataFrame:
    """Synthesize a matching feature vector from current telemetry and short-term deltas."""
    base_vals = {
        "cpu_usage_pct": cpu_usage_pct,
        "ram_usage_pct": ram_usage_pct,
        "disk_io_mbps": disk_io_mbps,
        "network_mbps": network_mbps,
        "active_requests": active_requests,
    }
    deltas = {
        "cpu_usage_pct": cpu_trend_delta,
        "ram_usage_pct": ram_trend_delta,
        "disk_io_mbps": cpu_trend_delta * 1.5,
        "network_mbps": cpu_trend_delta * 3.0,
        "active_requests": cpu_trend_delta * 6.0,
    }

    row: dict[str, float] = {}
    for name in feature_names:
        if name == "hour_sin":
            row[name] = math.sin(2.0 * math.pi * (hour_of_day % 24) / 24.0)
        elif name == "hour_cos":
            row[name] = math.cos(2.0 * math.pi * (hour_of_day % 24) / 24.0)
        elif name in base_vals:
            row[name] = base_vals[name]
        elif "_lag_" in name:
            col, k_str = name.rsplit("_lag_", 1)
            k = int(k_str)
            val = base_vals.get(col, 0.0) - deltas.get(col, 0.0) * min(k, 4) * 0.5
            row[name] = max(0.0, val)
        elif name.endswith("_roll_mean_5"):
            col = name.removesuffix("_roll_mean_5")
            row[name] = max(0.0, base_vals.get(col, 0.0) - deltas.get(col, 0.0))
        elif name.endswith("_roll_std_5"):
            col = name.removesuffix("_roll_std_5")
            row[name] = abs(deltas.get(col, 0.0)) * 0.8 + 1.0
        elif name.endswith("_delta_1"):
            col = name.removesuffix("_delta_1")
            row[name] = deltas.get(col, 0.0)
        else:
            row[name] = 0.0

    return pd.DataFrame([row], columns=feature_names)
