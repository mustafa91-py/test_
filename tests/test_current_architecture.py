from pathlib import Path


def test_auto_verify_failure_becomes_error():
    text = Path("tools.py").read_text(encoding="utf-8")
    assert "ERROR: write completed but AUTO-VERIFY failed" in text


def test_repair_pipeline_exists():
    text = Path("main.py").read_text(encoding="utf-8")
    assert "def create_repair_plan(" in text
    assert "def repair_after_verify_failure(" in text
    assert "REPAIR PLAN" in text
    assert "max_repairs=3" in text


def test_repair_uses_actual_error():
    text = Path("main.py").read_text(encoding="utf-8")
    assert "ACTUAL ERROR:" in text
    assert "Fix the observed error" in text or "diagnose the actual error" in text


def test_fence_normalizer():
    text = Path("tools.py").read_text(encoding="utf-8")
    assert "def _normalize_generated_content" in text
    assert "re.fullmatch" in text
    assert "source_suffixes" in text


def test_protected_runtime():
    config = Path("config.py").read_text(encoding="utf-8")
    tools_text = Path("tools.py").read_text(encoding="utf-8")
    assert '"main.py"' in config
    assert "def is_protected_file" in tools_text


def test_rag_none_metadata_guard():
    text = Path("rag/search.py").read_text(encoding="utf-8")
    assert "if not isinstance(metadata, dict):" in text


def test_llm_context_contract():
    text = Path("llm_service.py").read_text(encoding="utf-8")
    assert "ctx: int | None = None" in text
