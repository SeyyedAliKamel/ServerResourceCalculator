"""Live HTTP integration tests for the FastAPI ML server and static Web UI."""

import socket
import threading
import time

import requests
import uvicorn

from server.app import app


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _run_server(port: int) -> uvicorn.Server:
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(40):
        try:
            r = requests.get(f"http://127.0.0.1:{port}/api/meta", timeout=1)
            if r.status_code == 200:
                return server
        except Exception:
            time.sleep(0.1)
    raise RuntimeError("Test server failed to start")


def test_static_ui_and_metadata():
    port = _free_port()
    srv = _run_server(port)
    try:
        r_index = requests.get(f"http://127.0.0.1:{port}/", timeout=5)
        assert r_index.status_code == 200
        assert "Cloud Resource Consumption Predictor" in r_index.text

        assert requests.get(f"http://127.0.0.1:{port}/static/app.js", timeout=5).status_code == 200
        assert requests.get(f"http://127.0.0.1:{port}/static/style.css", timeout=5).status_code == 200

        meta = requests.get(f"http://127.0.0.1:{port}/api/meta", timeout=5).json()
        assert meta["dataset"]["row_count"] >= 1440
        assert len(meta["builtin_datasets"]) >= 4
        assert "en" in meta["i18n"] and "fa" in meta["i18n"]
    finally:
        srv.should_exit = True


def test_train_predict_upload_and_export_endpoints():
    port = _free_port()
    srv = _run_server(port)
    try:
        r_train = requests.post(
            f"http://127.0.0.1:{port}/api/train",
            json={"target_metric": "cpu_usage_pct", "forecast_horizon": 1, "train_ratio": 0.8},
            timeout=15,
        )
        assert r_train.status_code == 200
        tr_data = r_train.json()
        assert len(tr_data["models"]) == 3

        r_pred = requests.post(
            f"http://127.0.0.1:{port}/api/predict",
            json={"cpu_usage_pct": 55.0, "ram_usage_pct": 60.0, "model_id": "hist_gb"},
            timeout=15,
        )
        assert r_pred.status_code == 200
        assert "predicted_cpu_pct" in r_pred.json()

        r_md = requests.get(f"http://127.0.0.1:{port}/api/export/markdown?lang=fa", timeout=5)
        assert r_md.status_code == 200
        assert "گزارش پیش‌بینی مصرف منابع پردازشی" in r_md.text

        r_js = requests.get(f"http://127.0.0.1:{port}/api/export/json", timeout=5)
        assert r_js.status_code == 200
        assert '"training_comparison"' in r_js.text

        # Test CSV upload endpoint then reset back to sample
        csv_bytes = (
            "timestamp,cpu_usage_pct,ram_usage_pct\n"
            + "\n".join(f"2026-12-01T00:{i:02d}:00,{30 + (i % 35)},{45 + (i % 20)}" for i in range(55))
        ).encode("utf-8")
        r_up = requests.post(
            f"http://127.0.0.1:{port}/api/dataset/upload",
            files={"file": ("custom_trace.csv", csv_bytes, "text/csv")},
            timeout=10,
        )
        assert r_up.status_code == 200
        assert r_up.json()["dataset"]["row_count"] == 55

        r_reset = requests.post(f"http://127.0.0.1:{port}/api/dataset/sample", timeout=5)
        assert r_reset.status_code == 200
        assert r_reset.json()["dataset"]["row_count"] >= 1440

        r_sel = requests.post(f"http://127.0.0.1:{port}/api/dataset/select/cloud_workload_dataset", timeout=5)
        assert r_sel.status_code == 200
        assert r_sel.json()["dataset"]["row_count"] >= 1000
    finally:
        srv.should_exit = True
