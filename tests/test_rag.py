"""Unit tests for local TF-IDF RAG retrieval, JSON parsing, and fallback behavior."""

from core.rag import LocalKnowledgeIndex, ask_ml_advisor, parse_ai_json


def test_local_knowledge_index_finds_cloud_ml_docs():
    idx = LocalKnowledgeIndex()
    results = idx.search("proactive autoscaling HistGradientBoosting MAE RMSE", top_k=3)
    assert results
    sources = [chunk.source for chunk, _ in results]
    assert "ml_models_comparison.md" in sources or "autoscaling_and_bottlenecks.md" in sources


def test_parse_ai_json_handles_fenced_json():
    raw = """```json
    {
      "title": "CPU Spike Scaling Analysis",
      "summary": "HistGradientBoosting achieved lower RMSE by capturing lag momentum.",
      "scaling_action": "Scale Out (+1 Pod)",
      "key_drivers": ["cpu_usage_pct_lag_1", "active_requests"],
      "recommendations": ["Trigger HPA at 75% predicted CPU"]
    }
    ```"""
    advice = parse_ai_json(raw, ["autoscaling_and_bottlenecks.md"])
    assert advice.title == "CPU Spike Scaling Analysis"
    assert len(advice.key_drivers) == 2
    assert advice.used_llm is True


def test_ask_ml_advisor_fallback_without_api_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEYS", raising=False)
    advice = ask_ml_advisor("When should cloud auto-scaling trigger?", lang="en", api_key_override="")
    assert advice.used_llm is False
    assert advice.retrieved_sources
