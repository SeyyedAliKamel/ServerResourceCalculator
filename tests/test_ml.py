"""Unit tests for dataset loading, feature engineering, ML training, and live prediction."""

from core.dataset import load_sample_dataset, parse_csv_bytes
from core.features import build_supervised_dataset
from core.ml_pipeline import predict_all_resources, train_and_evaluate
from core.models import LivePredictRequest


def test_sample_dataset_and_supervised_features():
    df, summary = load_sample_dataset()
    assert summary.row_count == 1440
    assert "cpu_usage_pct" in summary.stats

    X, y, fnames, ts = build_supervised_dataset(df, target_col="cpu_usage_pct", horizon=3, lags=[1, 2, 3, 6])
    assert len(X) == len(y) == len(ts)
    assert "cpu_usage_pct_lag_1" in fnames
    assert "hour_sin" in fnames


def test_bitbrains_semicolon_csv_auto_detection():
    csv_text = (
        "Timestamp [ms];CPU usage [%];Memory usage [KB];Disk write throughput [KB/s];Network received throughput [KB/s]\n"
        + "\n".join(f"{i * 300000};{20 + (i % 50)};{500000 + i * 1000};{1024 + i * 10};{2048 + i * 20}" for i in range(60))
    )
    df, summary = parse_csv_bytes(csv_text.encode("utf-8"), "bitbrains_vm1.csv")
    assert summary.row_count == 60
    assert summary.detected_mapping["cpu_usage_pct"] == "CPU usage [%]"
    assert df["disk_io_mbps"].iloc[0] < 5.0  # converted from KB/s to MB/s


def test_train_and_compare_models_and_live_predict():
    df, summary = load_sample_dataset()
    result, _, _ = train_and_evaluate(
        df=df,
        dataset_name=summary.dataset_name,
        target_metric="cpu_usage_pct",
        forecast_horizon=1,
        train_ratio=0.8,
    )
    assert len(result.models) == 3
    assert sum(1 for m in result.models if m.is_best) == 1
    assert any(m.r2 > 0.7 for m in result.models)
    assert result.feature_importances

    # Overload scenario should trigger overload status
    pred = predict_all_resources(
        df,
        LivePredictRequest(
            cpu_usage_pct=92.0,
            ram_usage_pct=89.0,
            disk_io_mbps=320.0,
            network_mbps=650.0,
            active_requests=980.0,
            hour_of_day=15,
            cpu_trend_delta=6.0,
            ram_trend_delta=3.0,
            forecast_horizon=1,
            model_id="hist_gb",
        ),
    )
    assert pred.scaling_status == "overload"
    assert pred.predicted_cpu_pct > 75.0
