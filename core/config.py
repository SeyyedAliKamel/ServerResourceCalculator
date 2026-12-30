"""Configuration and path management for Cloud Resource Consumption Predictor."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
KAGGLE_DIR = DATA_DIR / "kaggle"
KNOWLEDGE_DIR = DATA_DIR / "knowledge"
SAMPLE_DATASET_PATH = DATA_DIR / "sample_cloud_trace.csv"

load_dotenv(BASE_DIR / ".env")


def get_gemini_api_key(override: str | None = None) -> str:
    """Return the primary active Gemini API key from UI override or environment."""
    keys = get_gemini_api_keys(override)
    return keys[0] if keys else ""


def get_gemini_api_keys(override: str | None = None) -> list[str]:
    """Return ordered list of Gemini API keys (UI override, GEMINI_API_KEY, GEMINI_API_KEYS)."""
    if override and override.strip():
        return [k.strip() for k in override.split(",") if k.strip()]

    keys: list[str] = []
    primary = os.getenv("GEMINI_API_KEY", "").strip()
    if primary:
        keys.append(primary)

    extra = os.getenv("GEMINI_API_KEYS", "").strip()
    if extra:
        for k in extra.split(","):
            cleaned = k.strip()
            if cleaned and cleaned not in keys:
                keys.append(cleaned)
    return keys


def get_gemini_model() -> str:
    """Return the configured Gemini model name."""
    return os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
