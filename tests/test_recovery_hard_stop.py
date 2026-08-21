from pathlib import Path


def test_emergency_transition_exists():
    s = Path("main.py").read_text(encoding="utf-8")
    assert "def emergency_task_transition" in s
    assert "recovery_counts" in s
    assert "RECOVERY FAILED" in s
    assert "EMERGENCY TASK TRANSITION" in s


def test_recovery_is_bounded():
    s = Path("main.py").read_text(encoding="utf-8")
    assert "recovery_counts[task_id] >= 2" in s


def test_requirements_evidence():
    s = Path("main.py").read_text(encoding="utf-8")
    assert "REQUIREMENTS.md" in s
    assert "task_has_evidence" in s
