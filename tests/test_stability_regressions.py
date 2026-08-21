from pathlib import Path


def test_rag_none_metadata_guard():
    text = Path("rag/search.py").read_text(encoding="utf-8")
    assert "if not isinstance(metadata, dict):" in text
    assert "metadata = {}" in text


def test_core_files_are_protected():
    config = Path("config.py").read_text(encoding="utf-8")
    tools = Path("tools.py").read_text(encoding="utf-8")
    assert '"requirements.txt"' in config
    assert "def is_protected_file" in tools
    assert "protected LocalForge file cannot be modified" in tools


def test_adaptive_planning_exists():
    main = Path("main.py").read_text(encoding="utf-8")
    assert "def estimate_task_count(" in main
    assert "minimum_tasks =" in main
    assert "minimum_tasks" in main
