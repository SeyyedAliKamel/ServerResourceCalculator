"""FastAPI server for Cloud Resource Consumption Prediction (ML)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal, Optional

from fastapi import FastAPI, File, HTTPException, Query, Response, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from core.config import get_gemini_api_key
from core.dataset import list_builtin_datasets, load_builtin_dataset, load_sample_dataset, parse_csv_bytes
from core.exporter import export_experiment_json, export_experiment_markdown
from core.i18n import STRINGS
from core.ml_pipeline import predict_all_resources, train_and_evaluate
from core.models import (
    AIAdvice,
    DatasetSummary,
    LivePredictionResult,
    LivePredictRequest,
    TrainRequest,
    TrainResult,
)
from core.rag import ask_ml_advisor

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(title="Cloud Resource Consumption Predictor", version="2.0.0")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

_STATE: dict[str, Any] = {
    "df": None,
    "summary": None,
    "last_train": None,
    "last_predict": None,
}


def _ensure_dataset() -> tuple[Any, DatasetSummary]:
    if _STATE["df"] is None:
        df, summary = load_sample_dataset()
        _STATE["df"] = df
        _STATE["summary"] = summary
    return _STATE["df"], _STATE["summary"]


def _latest_row_dict(df: Any) -> dict[str, float]:
    last = df.iloc[-1]
    prev = df.iloc[-2] if len(df) > 1 else last
    return {
        "cpu_usage_pct": round(float(last["cpu_usage_pct"]), 2),
        "ram_usage_pct": round(float(last["ram_usage_pct"]), 2),
        "disk_io_mbps": round(float(last["disk_io_mbps"]), 2),
        "network_mbps": round(float(last["network_mbps"]), 2),
        "active_requests": round(float(last["active_requests"]), 1),
        "cpu_trend_delta": round(float(last["cpu_usage_pct"] - prev["cpu_usage_pct"]), 2),
        "ram_trend_delta": round(float(last["ram_usage_pct"] - prev["ram_usage_pct"]), 2),
    }


class AIAdviseRequest(BaseModel):
    """Payload for Gemini + local RAG analysis."""

    query: str = Field(min_length=1, max_length=2000)
    lang: Literal["en", "fa"] = "en"
    api_key: Optional[str] = None


@app.get("/")
def serve_index() -> FileResponse:
    """Serve the Web UI entrypoint."""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/meta")
def get_metadata() -> dict[str, Any]:
    """Return UI translations, Gemini status, active dataset summary, and latest telemetry row."""
    df, summary = _ensure_dataset()
    return {
        "i18n": STRINGS,
        "gemini_configured": bool(get_gemini_api_key()),
        "builtin_datasets": list_builtin_datasets(),
        "dataset": summary.model_dump(),
        "latest_row": _latest_row_dict(df),
    }


@app.post("/api/dataset/select/{dataset_id}")
def select_builtin_dataset(dataset_id: str) -> dict[str, Any]:
    """Load one of the built-in or downloaded Kaggle datasets."""
    df, summary = load_builtin_dataset(dataset_id)
    _STATE["df"] = df
    _STATE["summary"] = summary
    _STATE["last_train"] = None
    _STATE["last_predict"] = None
    return {"dataset": summary.model_dump(), "latest_row": _latest_row_dict(df)}


@app.post("/api/dataset/sample")
def use_sample_dataset() -> dict[str, Any]:
    """Reset active dataset to the built-in sample cloud trace."""
    df, summary = load_sample_dataset()
    _STATE["df"] = df
    _STATE["summary"] = summary
    _STATE["last_train"] = None
    _STATE["last_predict"] = None
    return {"dataset": summary.model_dump(), "latest_row": _latest_row_dict(df)}


@app.post("/api/dataset/upload")
async def upload_dataset(file: UploadFile = File(...)) -> dict[str, Any]:
    """Upload and normalize a CSV cloud trace (Bitbrains, Alibaba, Google, Azure, or custom)."""
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    try:
        df, summary = parse_csv_bytes(content, file.filename or "uploaded_trace.csv")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    _STATE["df"] = df
    _STATE["summary"] = summary
    _STATE["last_train"] = None
    _STATE["last_predict"] = None
    return {"dataset": summary.model_dump(), "latest_row": _latest_row_dict(df)}


@app.post("/api/train", response_model=TrainResult)
def api_train(payload: TrainRequest) -> TrainResult:
    """Train and compare Ridge, RandomForest, and HistGradientBoosting on active dataset."""
    df, summary = _ensure_dataset()
    try:
        result, _, _ = train_and_evaluate(
            df=df,
            dataset_name=summary.dataset_name,
            target_metric=payload.target_metric,
            forecast_horizon=payload.forecast_horizon,
            train_ratio=payload.train_ratio,
            lags=payload.lags,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    _STATE["last_train"] = result
    return result


@app.post("/api/predict", response_model=LivePredictionResult)
def api_predict(payload: LivePredictRequest) -> LivePredictionResult:
    """Forecast future CPU, RAM, Disk I/O, and Network consumption from current telemetry."""
    df, _ = _ensure_dataset()
    try:
        result = predict_all_resources(df, payload)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    _STATE["last_predict"] = result
    return result


@app.post("/api/ai/advise", response_model=AIAdvice)
def api_ai_advise(payload: AIAdviseRequest) -> AIAdvice:
    """Explain active ML evaluation / live forecast using local RAG + Gemini."""
    return ask_ml_advisor(
        query=payload.query.strip(),
        lang=payload.lang,
        api_key_override=payload.api_key,
        train_result=_STATE["last_train"],
        live_prediction=_STATE["last_predict"],
    )


@app.get("/api/export/markdown")
def api_export_markdown(lang: Literal["en", "fa"] = Query(default="en")) -> Response:
    """Download ML experiment comparison and live forecast as Markdown."""
    _, summary = _ensure_dataset()
    md_text = export_experiment_markdown(
        dataset=summary,
        train_result=_STATE["last_train"],
        live_prediction=_STATE["last_predict"],
        lang=lang,
    )
    return Response(
        content=md_text,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="cloud_ml_report.md"'},
    )


@app.get("/api/export/json")
def api_export_json() -> Response:
    """Download ML experiment comparison and live forecast as JSON."""
    _, summary = _ensure_dataset()
    json_text = export_experiment_json(
        dataset=summary,
        train_result=_STATE["last_train"],
        live_prediction=_STATE["last_predict"],
    )
    return Response(
        content=json_text,
        media_type="application/json; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="cloud_ml_report.json"'},
    )
