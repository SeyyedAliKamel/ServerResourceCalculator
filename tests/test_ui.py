"""Live HTTP integration tests for the FastAPI server and static Web UI."""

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


def test_index_static_and_metadata_endpoints():
    port = _free_port()
    srv = _run_server(port)
    try:
        r_index = requests.get(f"http://127.0.0.1:{port}/", timeout=5)
        assert r_index.status_code == 200
        assert "ServerResourceCalculator" in r_index.text

        r_js = requests.get(f"http://127.0.0.1:{port}/static/app.js", timeout=5)
        assert r_js.status_code == 200

        r_css = requests.get(f"http://127.0.0.1:{port}/static/style.css", timeout=5)
        assert r_css.status_code == 200

        r_meta = requests.get(f"http://127.0.0.1:{port}/api/meta", timeout=5)
        assert r_meta.status_code == 200
        meta = r_meta.json()
        assert "frontend_packages" in meta["benchmarks"]
        assert "en" in meta["i18n"] and "fa" in meta["i18n"]
    finally:
        srv.should_exit = True


def test_calculate_multi_project_and_exports():
    port = _free_port()
    srv = _run_server(port)
    try:
        payload = {
            "server_config": {
                "platform": "docker_compose",
                "headroom_percent": 25.0,
                "ha_redundancy": "none",
                "db_replication_multiplier": 1.0,
            },
            "projects": [
                {
                    "project_name": "Landing SSR",
                    "scale_mode": "example",
                    "scale_example": "startup_saas",
                    "frontend_package": "nextjs_ssr",
                    "backend_framework": "none",
                    "include_database": False,
                },
                {
                    "project_name": "Core API",
                    "scale_mode": "example",
                    "scale_example": "startup_saas",
                    "frontend_package": "none",
                    "backend_framework": "fastapi_python",
                    "include_database": True,
                },
            ],
            "lang": "fa",
        }

        r_calc = requests.post(f"http://127.0.0.1:{port}/api/calculate", json=payload, timeout=5)
        assert r_calc.status_code == 200
        data = r_calc.json()
        assert len(data["projects"]) == 2
        assert data["projects"][0]["frontend"]["ram_gb"] > 0
        assert data["projects"][0]["backend"]["ram_gb"] == 0
        assert data["projects"][1]["backend"]["ram_gb"] > 0

        r_md = requests.post(f"http://127.0.0.1:{port}/api/export/markdown", json=payload, timeout=5)
        assert r_md.status_code == 200
        assert "گزارش محاسبه منابع سرور" in r_md.text

        r_js = requests.post(f"http://127.0.0.1:{port}/api/export/json", json=payload, timeout=5)
        assert r_js.status_code == 200
        assert '"recommended_vcpu_int"' in r_js.text
    finally:
        srv.should_exit = True
