from pathlib import Path


def test_fence_normalizer_exists():
    s = Path("tools.py").read_text(encoding="utf-8")
    assert "def _normalize_generated_content" in s
    assert "```python" in s


def test_auto_verify_exists():
    s = Path("tools.py").read_text(encoding="utf-8")
    assert "def verify_written_file" in s
    assert "py_compile" in s
    assert "pytest" in s


def test_prompt_forbids_fences():
    s = Path("prompts.py").read_text(encoding="utf-8")
    assert "NEVER wrap source code in Markdown fences" in s
