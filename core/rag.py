"""Local TF-IDF RAG retriever + Gemini API advisor for Cloud ML forecasting."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

import numpy as np
import requests
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from core.config import KNOWLEDGE_DIR, get_gemini_api_keys, get_gemini_model
from core.models import AIAdvice, LivePredictionResult, TrainResult


@dataclass
class KnowledgeChunk:
    """A searchable section from local cloud ML knowledge docs."""

    source: str
    title: str
    content: str


class LocalKnowledgeIndex:
    """Lightweight local TF-IDF index over data/knowledge/*.md."""

    def __init__(self) -> None:
        self.chunks: list[KnowledgeChunk] = []
        self._word_vectorizer = TfidfVectorizer(ngram_range=(1, 2), lowercase=True)
        self._char_vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), lowercase=True)
        self._word_matrix = None
        self._char_matrix = None
        self._build_index()

    def _build_index(self) -> None:
        chunks: list[KnowledgeChunk] = []
        if KNOWLEDGE_DIR.exists():
            for md_path in sorted(KNOWLEDGE_DIR.glob("*.md")):
                text = md_path.read_text(encoding="utf-8")
                sections = re.split(r"\n(?=##\s+)", text)
                for sec in sections:
                    cleaned = sec.strip()
                    if not cleaned:
                        continue
                    first_line = cleaned.splitlines()[0].lstrip("#").strip()
                    chunks.append(KnowledgeChunk(source=md_path.name, title=first_line, content=cleaned))

        self.chunks = chunks
        if chunks:
            corpus = [f"{c.title}\n{c.content}" for c in chunks]
            self._word_matrix = self._word_vectorizer.fit_transform(corpus)
            self._char_matrix = self._char_vectorizer.fit_transform(corpus)

    def search(self, query: str, top_k: int = 4) -> list[tuple[KnowledgeChunk, float]]:
        """Return top-k matching knowledge chunks with relevance scores."""
        if not self.chunks or not query.strip() or self._word_matrix is None:
            return []
        q_word = self._word_vectorizer.transform([query])
        q_char = self._char_vectorizer.transform([query])
        combined = 0.7 * cosine_similarity(q_word, self._word_matrix).flatten() + 0.3 * cosine_similarity(
            q_char, self._char_matrix
        ).flatten()
        top_indices = np.argsort(combined)[::-1][:top_k]
        return [(self.chunks[int(idx)], float(combined[int(idx)])) for idx in top_indices if combined[int(idx)] > 0.02]


_INDEX: LocalKnowledgeIndex | None = None


def get_knowledge_index() -> LocalKnowledgeIndex:
    """Return singleton LocalKnowledgeIndex."""
    global _INDEX
    if _INDEX is None:
        _INDEX = LocalKnowledgeIndex()
    return _INDEX


def parse_ai_json(raw_text: str, retrieved_sources: list[str]) -> AIAdvice:
    """Parse Gemini JSON response text into an AIAdvice model."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    data: dict[str, Any] = json.loads(cleaned)
    return AIAdvice(
        title=str(data.get("title", "Cloud ML Analysis")),
        summary=str(data.get("summary", "")),
        scaling_action=str(data.get("scaling_action", "Monitor")),
        key_drivers=[str(x) for x in data.get("key_drivers", [])],
        recommendations=[str(x) for x in data.get("recommendations", [])],
        retrieved_sources=retrieved_sources,
        used_llm=True,
    )


def _fallback_advice(
    query: str,
    retrieved: list[tuple[KnowledgeChunk, float]],
    lang: str,
    reason: str,
) -> AIAdvice:
    """Return local RAG-only fallback when Gemini API key is missing or unavailable."""
    sources = [f"{c.source}: {c.title}" for c, _ in retrieved]
    snippets = [c.content[:280].replace("\n", " ") + "..." for c, _ in retrieved[:2]]
    if lang == "fa":
        summary = f"پاسخ جستجوی محلی RAG (بدون تماس با Gemini: {reason})"
        title = f"تحلیل محلی: {query[:50]}"
        action = "بررسی معیارهای مدل و آستانه ۸۰٪"
    else:
        summary = f"Local RAG fallback (Gemini unavailable: {reason})."
        title = f"Local RAG Analysis: {query[:50]}"
        action = "Inspect model RMSE/R² and 80% scaling threshold"

    return AIAdvice(
        title=title,
        summary=summary,
        scaling_action=action,
        key_drivers=snippets,
        recommendations=[],
        retrieved_sources=sources,
        used_llm=False,
    )


def ask_ml_advisor(
    query: str,
    lang: str = "en",
    api_key_override: str | None = None,
    train_result: TrainResult | None = None,
    live_prediction: LivePredictionResult | None = None,
) -> AIAdvice:
    """Retrieve RAG docs + live ML experiment context and query Gemini for structured advice."""
    index = get_knowledge_index()
    retrieved = index.search(query, top_k=4)
    sources = [f"{c.source} ({c.title})" for c, _ in retrieved]

    api_keys = get_gemini_api_keys(api_key_override)
    if not api_keys:
        return _fallback_advice(
            query,
            retrieved,
            lang,
            "GEMINI_API_KEY is not configured" if lang != "fa" else "کلید GEMINI_API_KEY تنظیم نشده است",
        )

    context_parts = [f"[Doc: {c.source} | {c.title}]\n{c.content}" for c, _ in retrieved]
    if train_result:
        summary_models = [
            f"{m.model_id}: MAE={m.mae}, RMSE={m.rmse}, R2={m.r2}, MAPE={m.mape}%"
            for m in train_result.models
        ]
        top_feats = [f"{f.feature} ({f.importance})" for f in train_result.feature_importances[:5]]
        context_parts.append(
            f"[Active ML Experiment]\nDataset: {train_result.dataset_name}, Target: {train_result.target_metric}, "
            f"Horizon: {train_result.forecast_horizon}\nBest model: {train_result.best_model_id}\n"
            f"Metrics: {'; '.join(summary_models)}\nTop features: {', '.join(top_feats)}"
        )
    if live_prediction:
        context_parts.append(
            f"[Latest Live Forecast]\nModel: {live_prediction.model_used}, Horizon: {live_prediction.forecast_horizon}\n"
            f"Predicted CPU: {live_prediction.predicted_cpu_pct}%, RAM: {live_prediction.predicted_ram_pct}%, "
            f"Disk I/O: {live_prediction.predicted_disk_io_mbps} MB/s, Net: {live_prediction.predicted_network_mbps} Mbps\n"
            f"Status: {live_prediction.scaling_status}"
        )

    context_block = "\n\n---\n\n".join(context_parts)
    lang_instruction = (
        "Write ALL fields (title, summary, scaling_action, key_drivers, recommendations) in natural academic Persian (فارسی)."
        if lang == "fa"
        else "Write ALL fields (title, summary, scaling_action, key_drivers, recommendations) in clear English."
    )

    prompt = f"""You are an expert Cloud Infrastructure & Machine Learning researcher.
Use the retrieved knowledge documents and active experiment telemetry below to answer the user's question accurately.

Context:
{context_block}

User Question:
{query}

Instructions:
1. {lang_instruction}
2. Return ONLY a valid JSON object matching this exact schema:
{{
  "title": "short concise heading",
  "summary": "clear explanation referencing the metrics, features, or cloud trace behavior",
  "scaling_action": "short recommended action (e.g. Scale Out / Healthy / Rightsize Down)",
  "key_drivers": ["bullet 1", "bullet 2"],
  "recommendations": ["bullet 1", "bullet 2"]
}}"""

    model = get_gemini_model()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.25, "responseMimeType": "application/json"},
    }

    last_error = "Unknown error"
    for api_key in api_keys:
        try:
            resp = requests.post(url, params={"key": api_key}, json=payload, timeout=30)
            resp.raise_for_status()
            body = resp.json()
            parts = body["candidates"][0]["content"]["parts"]
            text_parts = [p["text"] for p in parts if "text" in p and not p.get("thought")]
            raw_text = text_parts[-1] if text_parts else parts[-1]["text"]
            return parse_ai_json(raw_text, sources)
        except Exception as exc:
            last_error = str(exc)

    return _fallback_advice(query, retrieved, lang, last_error)
