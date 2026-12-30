"""Local TF-IDF RAG retriever + Gemini API structured workload estimator."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

import numpy as np
import requests
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from core.config import KNOWLEDGE_DIR, get_gemini_api_keys, get_gemini_model, load_presets
from core.models import AIEstimate


@dataclass
class KnowledgeChunk:
    """A searchable section from local knowledge docs or presets."""

    source: str
    title: str
    content: str


class LocalKnowledgeIndex:
    """Lightweight local TF-IDF index over data/knowledge/*.md and presets.json."""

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
                    chunks.append(
                        KnowledgeChunk(
                            source=md_path.name,
                            title=first_line,
                            content=cleaned,
                        )
                    )

        for preset in load_presets():
            chunks.append(
                KnowledgeChunk(
                    source="presets.json",
                    title=preset["name_en"],
                    content=f"{preset['name_en']} - {preset['description_en']} | Config: {json.dumps(preset['config'])}",
                )
            )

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

        word_sims = cosine_similarity(q_word, self._word_matrix).flatten()
        char_sims = cosine_similarity(q_char, self._char_matrix).flatten()
        combined = 0.7 * word_sims + 0.3 * char_sims

        top_indices = np.argsort(combined)[::-1][:top_k]
        return [(self.chunks[int(idx)], float(combined[int(idx)])) for idx in top_indices if combined[int(idx)] > 0.02]


_INDEX: LocalKnowledgeIndex | None = None


def get_knowledge_index() -> LocalKnowledgeIndex:
    """Return singleton LocalKnowledgeIndex."""
    global _INDEX
    if _INDEX is None:
        _INDEX = LocalKnowledgeIndex()
    return _INDEX


def parse_ai_json(raw_text: str, retrieved_sources: list[str]) -> AIEstimate:
    """Parse Gemini JSON response text into an AIEstimate model."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    data: dict[str, Any] = json.loads(cleaned)
    return AIEstimate(
        workload_title=str(data.get("workload_title", "Custom Server Workload")),
        summary=str(data.get("summary", "")),
        recommended_vcpu=max(0.5, float(data.get("recommended_vcpu", 2.0))),
        recommended_ram_gb=max(0.5, float(data.get("recommended_ram_gb", 4.0))),
        recommended_disk_gb=max(10.0, float(data.get("recommended_disk_gb", 40.0))),
        recommended_iops=max(200, int(data.get("recommended_iops", 3000))),
        recommended_bandwidth_gb=max(10.0, float(data.get("recommended_bandwidth_gb", 200.0))),
        gpu_required=bool(data.get("gpu_required", False)),
        recommended_gpu_vram_gb=max(0.0, float(data.get("recommended_gpu_vram_gb", 0.0))),
        suggested_platform=str(data.get("suggested_platform", "linux_vps")),
        suggested_frontend=str(data.get("suggested_frontend", "none")),
        suggested_backend=str(data.get("suggested_backend", "none")),
        assumptions=[str(x) for x in data.get("assumptions", [])],
        caveats=[str(x) for x in data.get("caveats", [])],
        confidence=data.get("confidence", "medium") if data.get("confidence") in ("high", "medium", "low") else "medium",
        used_llm=True,
        retrieved_sources=retrieved_sources,
    )


def _fallback_estimate(
    query: str,
    retrieved: list[tuple[KnowledgeChunk, float]],
    lang: str,
    reason: str,
) -> AIEstimate:
    """Return a helpful RAG-only fallback when no Gemini API key is set or API fails."""
    sources = [f"{c.source}: {c.title}" for c, _ in retrieved]
    snippets = [c.content[:320].replace("\n", " ") + "..." for c, _ in retrieved[:2]]
    if lang == "fa":
        summary = (
            f"پاسخ بدون تماس با Gemini (حالت جستجوی محلی RAG) — {reason}\n\n"
            + ("\n".join(f"• {s}" for s in snippets) if snippets else "مورد مشابهی در دانش محلی یافت نشد.")
        )
        title = f"تخمین محلی برای: {query[:50]}"
        caveat = "کلید Gemini API تنظیم نشده یا در دسترس نیست؛ مقادیر زیر پایه هستند و می‌توانید در ماشین‌حساب ویرایش کنید."
    else:
        summary = (
            f"Local RAG fallback (Gemini unavailable: {reason}).\n\n"
            + ("\n".join(f"• {s}" for s in snippets) if snippets else "No close local knowledge chunks matched.")
        )
        title = f"RAG Fallback: {query[:50]}"
        caveat = "Set GEMINI_API_KEY in .env or the sidebar for full AI estimation."

    return AIEstimate(
        workload_title=title,
        summary=summary,
        recommended_vcpu=4.0,
        recommended_ram_gb=8.0,
        recommended_disk_gb=50.0,
        recommended_iops=5000,
        recommended_bandwidth_gb=250.0,
        gpu_required=False,
        recommended_gpu_vram_gb=0.0,
        assumptions=snippets,
        caveats=[caveat],
        confidence="low",
        used_llm=False,
        retrieved_sources=sources,
    )


def estimate_with_rag(
    query: str,
    lang: str = "en",
    api_key_override: str | None = None,
) -> AIEstimate:
    """Retrieve local RAG context and ask Gemini to estimate server resources as structured JSON."""
    index = get_knowledge_index()
    retrieved = index.search(query, top_k=4)
    sources = [f"{c.source} ({c.title})" for c, _ in retrieved]

    api_keys = get_gemini_api_keys(api_key_override)
    if not api_keys:
        return _fallback_estimate(
            query,
            retrieved,
            lang,
            "GEMINI_API_KEY is not configured" if lang != "fa" else "کلید GEMINI_API_KEY تنظیم نشده است",
        )

    context_block = "\n\n---\n\n".join(
        f"[Source: {c.source} | {c.title}]\n{c.content}" for c, _ in retrieved
    ) or "No direct local matches found; use standard server engineering benchmarks."

    lang_instruction = (
        "Write workload_title, summary, assumptions, and caveats in natural Persian (فارسی)."
        if lang == "fa"
        else "Write workload_title, summary, assumptions, and caveats in clear English."
    )

    prompt = f"""You are a senior infrastructure capacity planner.
Use the retrieved local reference knowledge below plus standard engineering sizing rules to estimate server resources for the user's request.

Retrieved Reference Context:
{context_block}

User Question:
{query}

Instructions:
1. {lang_instruction}
2. Return ONLY a valid JSON object matching this exact schema:
{{
  "workload_title": "string",
  "summary": "concise explanation of sizing rationale",
  "recommended_vcpu": number,
  "recommended_ram_gb": number,
  "recommended_disk_gb": number,
  "recommended_iops": integer,
  "recommended_bandwidth_gb": number,
  "gpu_required": boolean,
  "recommended_gpu_vram_gb": number,
  "suggested_platform": "linux_vps | docker_compose | kubernetes | windows_server | managed_paas",
  "suggested_frontend": "none | static_html_astro | react_vite_spa | vue_spa | angular_spa | nextjs_ssr | nuxt_ssr | sveltekit_ssr",
  "suggested_backend": "none | fastapi_python | django_python | nodejs_express | go_gin | laravel_php | aspnet_core | spring_boot | pytorch_vllm",
  "assumptions": ["string"],
  "caveats": ["string"],
  "confidence": "high | medium | low"
}}"""

    model = get_gemini_model()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
        },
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

    return _fallback_estimate(query, retrieved, lang, last_error)
