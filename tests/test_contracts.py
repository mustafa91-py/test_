import inspect


def test_core_imports():
    import config
    import db_manager
    import llm_service
    import prompts
    import tools
    import rag.indexer
    import rag.search
    import rag.vector_store


def test_ask_agent_supports_ctx():
    from llm_service import ask_agent
    assert "ctx" in inspect.signature(ask_agent).parameters


def test_task_driven_main():
    text = open("main.py", encoding="utf-8").read()
    assert "create_plan(goal)" in text
    assert "TASKS.md" in text
    assert "DONE rejected" in text
    assert 'command == "WRITE"' in text
    assert 'content = tag(response, "CONTENT")' in text
