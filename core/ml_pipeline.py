"""Scikit-learn training, chronological evaluation, feature importance, and live forecasting."""

from __future__ import annotations

import time
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from core.dataset import TARGET_METRICS
from core.features import build_single_feature_vector, build_supervised_dataset
from core.models import (
    FeatureImportanceItem,
    LivePredictionResult,
    LivePredictRequest,
    ModelMetrics,
    TrainResult,
)

MODEL_SPECS: dict[str, dict[str, str]] = {
    "ridge": {
        "name_en": "Ridge Regression (Linear Baseline)",
        "name_fa": "رگرسیون Ridge (خط پایه خطی)",
    },
    "random_forest": {
        "name_en": "Random Forest Regressor",
        "name_fa": "جنگل تصادفی (Random Forest)",
    },
    "hist_gb": {
        "name_en": "HistGradientBoosting Regressor",
        "name_fa": "تقویت گرادیان هیستوگرامی (HistGradientBoosting)",
    },
}


def _make_estimator(model_id: str) -> Any:
    if model_id == "ridge":
        return Pipeline([("scaler", StandardScaler()), ("model", Ridge(alpha=1.0))])
    if model_id == "random_forest":
        return RandomForestRegressor(n_estimators=80, max_depth=12, random_state=42, n_jobs=-1)
    if model_id == "hist_gb":
        return HistGradientBoostingRegressor(max_iter=120, max_depth=6, learning_rate=0.08, random_state=42)
    raise ValueError(f"Unknown model_id: {model_id}")


def _safe_mape(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    denom = np.maximum(np.abs(y_true), 1.0)
    return float(np.mean(np.abs(y_true - y_pred) / denom) * 100.0)


def _extract_feature_importances(
    best_model: Any,
    best_model_id: str,
    X_test: pd.DataFrame,
    y_test: pd.Series,
    feature_names: list[str],
    top_n: int = 10,
) -> list[FeatureImportanceItem]:
    if best_model_id == "random_forest":
        raw_imp = np.asarray(best_model.feature_importances_, dtype=float)
    elif best_model_id == "ridge":
        coefs = np.abs(best_model.named_steps["model"].coef_)
        raw_imp = np.asarray(coefs, dtype=float)
    else:
        perm = permutation_importance(best_model, X_test, y_test, n_repeats=3, random_state=42, n_jobs=-1)
        raw_imp = np.maximum(perm.importances_mean, 0.0)

    total = float(raw_imp.sum()) or 1.0
    norm_imp = raw_imp / total
    pairs = sorted(zip(feature_names, norm_imp), key=lambda x: x[1], reverse=True)[:top_n]
    return [FeatureImportanceItem(feature=name, importance=round(float(val), 4)) for name, val in pairs]


def train_and_evaluate(
    df: pd.DataFrame,
    dataset_name: str,
    target_metric: str = "cpu_usage_pct",
    forecast_horizon: int = 1,
    train_ratio: float = 0.8,
    lags: list[int] | None = None,
) -> tuple[TrainResult, dict[str, Any], list[str]]:
    """Train and compare all 3 ML models chronologically; return result, fitted models, and feature names."""
    if lags is None:
        lags = [1, 2, 3, 6]

    X, y, feature_names, timestamps = build_supervised_dataset(
        df, target_col=target_metric, horizon=forecast_horizon, lags=lags
    )
    if len(X) < 30:
        raise ValueError("Dataset needs at least 40 rows after lag/horizon alignment to train ML models.")

    split_idx = int(len(X) * train_ratio)
    split_idx = max(15, min(split_idx, len(X) - 10))

    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]
    test_ts = timestamps[split_idx:]

    metrics_list: list[ModelMetrics] = []
    fitted_models: dict[str, Any] = {}
    preds_by_model: dict[str, list[float]] = {}

    y_test_arr = y_test.to_numpy(dtype=float)

    for model_id, meta in MODEL_SPECS.items():
        est = _make_estimator(model_id)
        t0 = time.perf_counter()
        est.fit(X_train, y_train)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        y_pred = np.asarray(est.predict(X_test), dtype=float)
        if target_metric in ("cpu_usage_pct", "ram_usage_pct"):
            y_pred = np.clip(y_pred, 0.0, 100.0)
        else:
            y_pred = np.clip(y_pred, 0.0, None)

        mae = float(mean_absolute_error(y_test_arr, y_pred))
        rmse = float(np.sqrt(mean_squared_error(y_test_arr, y_pred)))
        r2 = float(r2_score(y_test_arr, y_pred))
        mape = _safe_mape(y_test_arr, y_pred)

        fitted_models[model_id] = est
        preds_by_model[model_id] = [round(float(v), 2) for v in y_pred.tolist()]
        metrics_list.append(
            ModelMetrics(
                model_id=model_id,
                name_en=meta["name_en"],
                name_fa=meta["name_fa"],
                mae=round(mae, 3),
                rmse=round(rmse, 3),
                r2=round(r2, 4),
                mape=round(mape, 2),
                train_time_ms=round(elapsed_ms, 1),
                is_best=False,
            )
        )

    best_metric = min(metrics_list, key=lambda m: m.rmse)
    best_metric.is_best = True
    best_id = best_metric.model_id

    importances = _extract_feature_importances(
        fitted_models[best_id], best_id, X_test, y_test, feature_names
    )

    # Downsample chart series if test set is huge (>220 points)
    step = max(1, len(test_ts) // 220)
    chart_ts = test_ts[::step]
    chart_actual = [round(float(v), 2) for v in y_test_arr[::step].tolist()]
    chart_preds = {mid: vals[::step] for mid, vals in preds_by_model.items()}

    result = TrainResult(
        dataset_name=dataset_name,
        target_metric=target_metric,
        forecast_horizon=forecast_horizon,
        train_rows=len(X_train),
        test_rows=len(X_test),
        best_model_id=best_id,
        models=metrics_list,
        test_timestamps=chart_ts,
        actual_series=chart_actual,
        predicted_series_by_model=chart_preds,
        feature_importances=importances,
    )
    return result, fitted_models, feature_names


def predict_all_resources(
    df: pd.DataFrame,
    req: LivePredictRequest,
) -> LivePredictionResult:
    """Train/use chosen model across all 4 cloud resources for live multi-metric forecasting."""
    predicted: dict[str, float] = {}
    feature_names: list[str] = []

    for metric in TARGET_METRICS:
        X, y, fnames, _ = build_supervised_dataset(df, target_col=metric, horizon=req.forecast_horizon)
        feature_names = fnames
        est = _make_estimator(req.model_id)
        est.fit(X, y)

        x_live = build_single_feature_vector(
            feature_names=feature_names,
            cpu_usage_pct=req.cpu_usage_pct,
            ram_usage_pct=req.ram_usage_pct,
            disk_io_mbps=req.disk_io_mbps,
            network_mbps=req.network_mbps,
            active_requests=req.active_requests,
            hour_of_day=req.hour_of_day,
            cpu_trend_delta=req.cpu_trend_delta,
            ram_trend_delta=req.ram_trend_delta,
        )
        val = float(est.predict(x_live)[0])
        if metric in ("cpu_usage_pct", "ram_usage_pct"):
            val = float(np.clip(val, 0.0, 100.0))
        else:
            val = max(0.0, val)
        predicted[metric] = round(val, 2)

    p_cpu = predicted["cpu_usage_pct"]
    p_ram = predicted["ram_usage_pct"]
    p_disk = predicted["disk_io_mbps"]
    p_net = predicted["network_mbps"]

    if p_cpu >= 80.0 or p_ram >= 80.0:
        status = "overload"
        bottleneck = "CPU" if p_cpu >= p_ram else "RAM"
        rec_en = (
            f"Overload predicted ({bottleneck} reaching {max(p_cpu, p_ram):.1f}%). "
            "Trigger proactive horizontal scale-out or pre-warm an extra container/VM."
        )
        rec_fa = (
            f"هشدار اشباع منابع ({bottleneck} به {max(p_cpu, p_ram):.1f}% می‌رسد). "
            "پیشنهاد می‌شود مقیاس‌دهی افقی پیش‌دستانه (Proactive Scale-Out) یا افزایش نود انجام شود."
        )
    elif p_cpu <= 22.0 and p_ram <= 30.0:
        status = "underutilized"
        bottleneck = None
        rec_en = (
            "Low predicted utilization across CPU and RAM. "
            "Consider scaling down or consolidating workloads to save cloud compute cost."
        )
        rec_fa = (
            "مصرف پیش‌بینی‌شده پایین است. می‌توان برای کاهش هزینه ابری، "
            "منابع VM را کوچک‌تر کرد یا چند بارکاری را تجمیع نمود."
        )
    else:
        status = "healthy"
        bottleneck = None
        rec_en = "Predicted resource consumption is within the optimal operating range (30%–75%). No scaling action needed."
        rec_fa = "مصرف پیش‌بینی‌شده منابع در محدوده پایدار و بهینه قرار دارد و نیاز به تغییر مقیاس نیست."

    return LivePredictionResult(
        model_used=req.model_id,
        forecast_horizon=req.forecast_horizon,
        predicted_cpu_pct=p_cpu,
        predicted_ram_pct=p_ram,
        predicted_disk_io_mbps=p_disk,
        predicted_network_mbps=p_net,
        scaling_status=status,
        bottleneck_resource=bottleneck,
        recommendation_en=rec_en,
        recommendation_fa=rec_fa,
    )
