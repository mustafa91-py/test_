from pathlib import Path

def test_fence_normalization_and_auto_verify_present():
    s=Path('tools.py').read_text(encoding='utf-8')
    assert 'def _normalize_generated_content' in s
    assert 'def verify_written_file' in s
    assert 'py_compile' in s
    assert 'pytest' in s

def test_prompt_forbids_fences_and_requires_testing():
    s=Path('prompts.py').read_text(encoding='utf-8')
    assert 'NEVER wrap source code in Markdown fences' in s
    assert 'TASK_DONE requires successful verification evidence' in s

def test_rag_is_lazy_and_hardened():
    tools=Path('tools.py').read_text(encoding='utf-8')
    rag=Path('rag/search.py').read_text(encoding='utf-8')
    assert 'from rag import CodeIndexer, CodeSearcher' not in tools
    assert 'if not isinstance(metadata, dict):' in rag

def test_runtime_task_loop_present():
    s=Path('main.py').read_text(encoding='utf-8')
    assert 'def deterministic_escape' in s
    assert 'recovery_attempts' in s
    assert 'NEVER READ TASKS.md' in s


def test_task_done_requires_evidence():
    s=Path("main.py").read_text(encoding="utf-8")
    assert "TASK_DONE rejected" in s
    assert "AUTO-VERIFY/TEST/CMD evidence" in s
