from pathlib import Path
import tools


def test_invalid_python_write_is_reported_as_verify_error(tmp_path):
    # The actual tools module writes inside its workspace, so use a dedicated
    # temporary filename and clean it after.
    name = "_localforge_verify_bad.py"
    try:
        result = tools.write_file(name, "def broken(:\n    pass\n")
        assert result.startswith("ERROR: write completed but AUTO-VERIFY failed")
    finally:
        path = Path(tools.safe_path(name))
        if path.is_file():
            path.unlink()


def test_valid_python_write_executes_and_passes(tmp_path):
    name = "_localforge_verify_good.py"
    try:
        result = tools.write_file(
            name,
            "def add(a, b):\n    return a + b\n\n"
            "assert add(2, 3) == 5\n",
        )
        assert result.startswith("SUCCESS: wrote")
        assert "AUTO-VERIFY PASS" in result
    finally:
        path = Path(tools.safe_path(name))
        if path.is_file():
            path.unlink()
