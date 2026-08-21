from __future__ import annotations
import os

WORKSPACE = os.path.abspath(os.path.dirname(__file__))

OLLAMA_URL = os.getenv("LOCALFORGE_OLLAMA_URL", "http://localhost:11434/api/generate")
MODEL = os.getenv("LOCALFORGE_MODEL", "qwen2.5-coder:7b-instruct")

DB_NAME = os.path.join(WORKSPACE, "agent_memory.db")

# RAG
RAG_DIR = os.path.join(WORKSPACE, "rag")
CHROMA_DIR = os.path.join(RAG_DIR, "chroma")
CHROMA_COLLECTION = "localforge_code"
EMBEDDING_MODEL = os.getenv(
    "LOCALFORGE_EMBEDDING_MODEL",
    "sentence-transformers/all-MiniLM-L6-v2",
)
CODE_CHUNK_LINES = 50
RAG_TOP_K = 6

# Autonomous runtime
AUTONOMOUS_HOURS = float(os.getenv("LOCALFORGE_AUTONOMOUS_HOURS", "0"))  # 0 = unlimited
MAX_STEPS = int(os.getenv("LOCALFORGE_MAX_STEPS", "0"))  # 0 = unlimited
MAX_SAME_FAILURES = int(os.getenv("LOCALFORGE_MAX_SAME_FAILURES", "5"))
SUMMARY_EVERY_STEPS = int(os.getenv("LOCALFORGE_SUMMARY_EVERY", "15"))

# RTX 4070 8 GB friendly defaults
CONTEXT_SIZE = int(os.getenv("LOCALFORGE_CONTEXT", "8192"))
TEMPERATURE = float(os.getenv("LOCALFORGE_TEMPERATURE", "0.15"))
NUM_GPU = int(os.getenv("LOCALFORGE_NUM_GPU", "99"))
NUM_THREAD = int(os.getenv(
    "LOCALFORGE_NUM_THREAD", str(max(4, os.cpu_count() or 8))
))
KEEP_ALIVE = os.getenv("LOCALFORGE_KEEP_ALIVE", "15m")

COMMAND_TIMEOUT = int(os.getenv("LOCALFORGE_COMMAND_TIMEOUT", "3600"))
PIP_TIMEOUT = int(os.getenv("LOCALFORGE_PIP_TIMEOUT", "3600"))
VENV_DIR = os.path.join(WORKSPACE, ".venv")

TASKS_FILE = os.path.join(WORKSPACE, "TASKS.md")
FINAL_REPORT_FILE = os.path.join(WORKSPACE, "FINAL_REPORT.md")

ALLOW_DELETE = True

INDEX_EXTENSIONS = {
    ".py", ".md", ".txt", ".json", ".yaml", ".yml", ".toml",
    ".ini", ".cfg", ".js", ".jsx", ".ts", ".tsx", ".html",
    ".css", ".scss", ".sql", ".bat", ".cmd", ".ps1", ".sh",
}

EXCLUDED_DIRS = {
    ".git", ".idea", ".vscode", "__pycache__", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", ".venv", "venv", "env",
    "node_modules", "temp", "rag",
}

PROTECTED_FILES = {
    "main.py", "config.py", "tools.py", "llm_service.py",
    "db_manager.py", "prompts.py", "bootstrap.py", "requirements.txt",
    "rag/__init__.py", "rag/indexer.py", "rag/search.py",
    "rag/vector_store.py", "rag/embeddings.py",
}

RUN_PYTEST_ALWAYS = True
RUN_UNITTEST_ALWAYS = True
ALLOW_SELF_MODIFY = True
