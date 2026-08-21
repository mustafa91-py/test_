from pathlib import Path
import tools


def test_repair_pipeline_contract():
    s = Path("main.py").read_text(encoding="utf-8")
    assert "def create_repair_plan(" in s
    assert "def repair_after_verify_failure(" in s
    assert "ACTUAL ERROR:" in s
    assert "max_repairs=3" in s


def test_generated_fence_is_removed():
    name = "_fence_check.py"
    try:
        result = tools.write_file(
            name,
            "```python\nassert 2 + 3 == 5\n```",
        )
        assert result.startswith("SUCCESS: wrote")
        assert "AUTO-VERIFY PASS" in result
        content = Path(tools.safe_path(name)).read_text(encoding="utf-8")
        assert "```python" not in content
        assert "assert 2 + 3 == 5" in content
    finally:
        path = Path(tools.safe_path(name))
        if path.exists():
            path.unlink()
