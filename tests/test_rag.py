"""Unit tests for local TF-IDF RAG retrieval, JSON parsing, and fallback behavior."""

from core.rag import LocalKnowledgeIndex, estimate_with_rag, parse_ai_json


def test_local_knowledge_index_finds_minecraft_doc():
    idx = LocalKnowledgeIndex()
    results = idx.search("modded minecraft server 30 players", top_k=3)
    assert results
    sources = [chunk.source for chunk, _ in results]
    assert "game_and_custom_servers.md" in sources


def test_parse_ai_json_handles_fenced_json():
    raw = """```json
    {
      "workload_title": "Modded Minecraft (30 players)",
      "summary": "Needs high single-core clock speed and generous JVM RAM.",
      "recommended_vcpu": 6,
      "recommended_ram_gb": 16,
      "recommended_disk_gb": 80,
      "recommended_iops": 15000,
      "recommended_bandwidth_gb": 500,
      "gpu_required": false,
      "recommended_gpu_vram_gb": 0,
      "suggested_platform": "linux_vps",
      "suggested_frontend": "none",
      "suggested_backend": "none",
      "assumptions": ["150 mods"],
      "caveats": ["High single-thread CPU needed"],
      "confidence": "high"
    }
    ```"""
    est = parse_ai_json(raw, ["game_and_custom_servers.md"])
    assert est.recommended_vcpu == 6.0
    assert est.recommended_ram_gb == 16.0
    assert est.confidence == "high"
    assert est.used_llm is True


def test_estimate_with_rag_fallback_without_api_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEYS", raising=False)
    est = estimate_with_rag("What do I need for a Minecraft server?", lang="en", api_key_override="")
    assert est.used_llm is False
    assert est.retrieved_sources
    assert est.recommended_ram_gb > 0
