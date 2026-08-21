def test_basic_imports():
    import config
    import db_manager
    import llm_service
    import rag
    import tools

def test_model_config():
    from config import MODEL
    assert MODEL.startswith('qwen2.5-coder')
