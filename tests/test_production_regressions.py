from pathlib import Path


def test_task_title_recovery_variable_is_defined():
    text = Path("main.py").read_text(encoding="utf-8")
    assert "task_title" in text
    assert "recovery_prompt(" in text


def test_terminal_banner_exists():
    text = Path("main.py").read_text(encoding="utf-8")
    assert "def terminal_banner(" in text


def test_rag_metadata_guard():
    text = Path("rag/search.py").read_text(encoding="utf-8")
    assert "if not isinstance(metadata, dict):" in text
    assert "metadata = {}" in text


def test_protected_requirements():
    config = Path("config.py").read_text(encoding="utf-8")
    tools = Path("tools.py").read_text(encoding="utf-8")
    assert '"requirements.txt"' in config
    assert "def is_protected_file" in tools


def test_ctx_contract():
    text = Path("llm_service.py").read_text(encoding="utf-8")
    assert "ctx: int | None = None" in text
