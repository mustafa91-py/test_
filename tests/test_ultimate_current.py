from pathlib import Path


def test_unlimited_runtime():
    c = Path("config.py").read_text(encoding="utf-8")
    assert 'AUTONOMOUS_HOURS = float(os.getenv("LOCALFORGE_AUTONOMOUS_HOURS", "0"))' in c
    assert 'MAX_STEPS = int(os.getenv("LOCALFORGE_MAX_STEPS", "0"))' in c


def test_full_test_runner():
    t = Path("tools.py").read_text(encoding="utf-8")
    assert "def verify_full_project(" in t
    assert '"PYTEST"' in t
    assert '"UNITTEST"' in t


def test_cmd_test_split():
    m = Path("main.py").read_text(encoding="utf-8")
    assert 'if command == "TEST":' in m
    assert 'if command == "CMD":' in m
    assert "verify_full_project()" in m


def test_auto_repair_pipeline():
    m = Path("main.py").read_text(encoding="utf-8")
    assert "def create_repair_plan(" in m
    assert "def repair_after_verify_failure(" in m
    assert "REPAIR PLAN" in m
    assert "max_repairs=3" in m


def test_real_verify_failure_is_error():
    t = Path("tools.py").read_text(encoding="utf-8")
    assert "ERROR: write completed but AUTO-VERIFY failed" in t


def test_self_modify_enabled():
    c = Path("config.py").read_text(encoding="utf-8")
    assert "ALLOW_SELF_MODIFY = True" in c
