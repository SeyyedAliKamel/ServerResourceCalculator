"""FastAPI backend serving the static HTML/CSS/JS Web UI and calculator/RAG APIs."""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from core.calculator import calculate_server
from core.config import get_gemini_api_key, load_benchmarks, load_presets
from core.exporter import export_json, export_markdown
from core.i18n import STRINGS
from core.models import AIEstimate, ProjectSpec, ServerCalculationResult, ServerConfig
from core.rag import estimate_with_rag

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(title="ServerResourceCalculator", version="1.0.0")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class CalculateRequest(BaseModel):
    """Payload for calculating single or multi-project server resources."""

    server_config: ServerConfig = Field(default_factory=ServerConfig)
    projects: list[ProjectSpec] = Field(min_length=1)
    lang: Literal["en", "fa"] = "en"


class AIQueryRequest(BaseModel):
    """Payload for Gemini + local RAG workload estimation."""

    query: str = Field(min_length=1, max_length=2000)
    lang: Literal["en", "fa"] = "en"
    api_key: Optional[str] = None


@app.get("/")
def serve_index() -> FileResponse:
    """Serve the single-page Web UI."""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/meta")
def get_metadata() -> dict:
    """Return reference benchmarks, presets, UI translations, and Gemini config status."""
    return {
        "benchmarks": load_benchmarks(),
        "presets": load_presets(),
        "i18n": STRINGS,
        "gemini_configured": bool(get_gemini_api_key()),
    }


@app.post("/api/calculate", response_model=ServerCalculationResult)
def api_calculate(payload: CalculateRequest) -> ServerCalculationResult:
    """Calculate combined server resources with separate Frontend & Backend breakdowns."""
    try:
        return calculate_server(payload.server_config, payload.projects)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/export/markdown")
def api_export_markdown(payload: CalculateRequest) -> Response:
    """Return downloadable Markdown report."""
    result = calculate_server(payload.server_config, payload.projects)
    md_text = export_markdown(result, lang=payload.lang)
    return Response(
        content=md_text,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="server_sizing_report.md"'},
    )


@app.post("/api/export/json")
def api_export_json(payload: CalculateRequest) -> Response:
    """Return downloadable JSON report."""
    result = calculate_server(payload.server_config, payload.projects)
    json_text = export_json(result)
    return Response(
        content=json_text,
        media_type="application/json; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="server_sizing_report.json"'},
    )


@app.post("/api/ai/estimate", response_model=AIEstimate)
def api_ai_estimate(payload: AIQueryRequest) -> AIEstimate:
    """Run local TF-IDF RAG retrieval + Gemini API structured estimation."""
    return estimate_with_rag(
        query=payload.query.strip(),
        lang=payload.lang,
        api_key_override=payload.api_key,
    )
