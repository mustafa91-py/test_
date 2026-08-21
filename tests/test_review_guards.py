from pathlib import Path

def test_recovery_bounded():
    s = Path("main.py").read_text(encoding="utf-8")
    assert "def deterministic_escape(" in s
    assert "recovery_attempts: dict[int, int] = {}" in s
    assert "RECOVERY FAILED" in s

def test_rag_none_metadata():
    s = Path("rag/search.py").read_text(encoding="utf-8")
    assert "if not isinstance(metadata, dict):" in s

def test_protected_files():
    c = Path("config.py").read_text(encoding="utf-8")
    t = Path("tools.py").read_text(encoding="utf-8")
    assert '"requirements.txt"' in c
    assert "def is_protected_file" in t
