from pathlib import Path

def test_terminal_banner():
    s = Path("main.py").read_text(encoding="utf-8")
    assert "def terminal_banner(" in s

def test_loop_guards():
    s = Path("main.py").read_text(encoding="utf-8")
    assert "def is_redundant_action(" in s
    assert "NO-PROGRESS GUARD" in s
    assert "QWEN FORCED RECOVERY" in s
    assert "last_action" in s
    assert "last_result" in s

def test_task_read_forbidden():
    s = Path("main.py").read_text(encoding="utf-8")
    assert "NEVER use READ on TASKS.MD." in s

def test_ctx():
    s = Path("llm_service.py").read_text(encoding="utf-8")
    assert "ctx: int | None = None" in s
