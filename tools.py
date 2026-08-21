from __future__ import annotations

import hashlib
import os
import platform
import subprocess
import sys
from pathlib import Path

from config import (
    WORKSPACE,
    VENV_DIR,
    COMMAND_TIMEOUT,
    PIP_TIMEOUT,
    ALLOW_DELETE,
)
from db_manager import (
    get_file_cache,
    set_file_cache,
    log_package_install,
)
from rag import CodeIndexer, CodeSearcher

try:
    from ddgs import DDGS
except Exception:
    try:
        from duckduckgo_search import DDGS
    except Exception:
        DDGS = None


def safe_path(filename: str) -> str:
    text = str(filename or "").strip().replace("\\", os.sep)
    if not text:
        return "ERROR: empty path"

    target = os.path.abspath(
        os.path.join(WORKSPACE, text.lstrip("/\\"))
    )
    root = os.path.abspath(WORKSPACE)

    try:
        if os.path.commonpath([target, root]) != root:
            return "ERROR: path escapes workspace"
    except ValueError:
        return "ERROR: invalid path"

    return target


def rel(path: str) -> str:
    return os.path.relpath(path, WORKSPACE).replace("\\", "/")


def file_hash(path: str):
    try:
        hasher = hashlib.sha256()
        with open(path, "rb") as handle:
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                hasher.update(block)
        return hasher.hexdigest()
    except Exception:
        return None


def list_dir() -> str:
    excluded = {
        ".git",
        ".venv",
        "__pycache__",
        "node_modules",
        "rag",
        "temp",
    }

    lines = []
    for root, dirs, files in os.walk(WORKSPACE):
        dirs[:] = [
            directory
            for directory in dirs
            if directory not in excluded
        ]
        lines.append(f"DIR {rel(root)}")
        for filename in sorted(files):
            if not filename.endswith(".db"):
                lines.append(
                    f"  FILE {rel(os.path.join(root, filename))}"
                )
    return "\n".join(lines)


def read_file(filename: str) -> str:
    path = safe_path(filename)
    if path.startswith("ERROR"):
        return path
    if not os.path.isfile(path):
        return "ERROR: file not found"

    digest = file_hash(path)
    cached = get_file_cache(rel(path), digest)
    if cached is not None:
        return cached

    try:
        content = Path(path).read_text(encoding="utf-8")
    except Exception as exc:
        return f"ERROR: {exc}"

    set_file_cache(rel(path), digest, content)
    return content



def is_protected_file(filename: str) -> bool:
    from config import PROTECTED_FILES
    candidate = str(filename).strip().replace("\\", "/").lstrip("./")
    return candidate in PROTECTED_FILES


def write_file(filename: str, content: str) -> str:
    if is_protected_file(filename):
        return (
            f"ERROR: protected LocalForge file cannot be modified: {filename}. "
            "Create an application/project file instead."
        )

    path = safe_path(filename)
    if path.startswith("ERROR"):
        return path

    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        Path(path).write_text(
            str(content),
            encoding="utf-8",
            newline="\n",
        )
        digest = file_hash(path)
        if digest:
            set_file_cache(rel(path), digest, str(content))
        return f"SUCCESS: wrote {rel(path)}"
    except Exception as exc:
        return f"ERROR: write failed: {exc}"


def delete_file(filename: str) -> str:
    if not ALLOW_DELETE:
        return "ERROR: delete disabled"

    path = safe_path(filename)
    if path.startswith("ERROR"):
        return path

    try:
        os.remove(path)
        return f"SUCCESS: deleted {rel(path)}"
    except Exception as exc:
        return f"ERROR: delete failed: {exc}"


def _venv_python() -> str:
    return os.path.join(
        VENV_DIR,
        "Scripts" if os.name == "nt" else "bin",
        "python.exe" if os.name == "nt" else "python",
    )


def ensure_venv() -> None:
    if os.path.isfile(_venv_python()):
        return

    subprocess.run(
        [sys.executable, "-m", "venv", VENV_DIR],
        cwd=WORKSPACE,
        check=True,
        capture_output=True,
        text=True,
        timeout=300,
    )


def run_command(command: str) -> str:
    command = str(command or "").strip()
    if not command:
        return "ERROR: empty command"

    normalized = command.lower()
    is_pip = (
        normalized.startswith("pip ")
        or normalized.startswith("pip3 ")
        or " -m pip " in normalized
    )
    actual = command

    if is_pip:
        try:
            ensure_venv()
        except Exception as exc:
            return f"ERROR: venv creation failed: {exc}"

        python_bin = _venv_python()
        if normalized.startswith("pip "):
            actual = f'"{python_bin}" -m pip {command[4:]}'
        elif normalized.startswith("pip3 "):
            actual = f'"{python_bin}" -m pip {command[5:]}'
        elif normalized.startswith("python -m pip "):
            actual = f'"{python_bin}" -m pip {command[14:]}'
        elif normalized.startswith("py -m pip "):
            actual = f'"{python_bin}" -m pip {command[10:]}'

    timeout = PIP_TIMEOUT if is_pip else COMMAND_TIMEOUT

    try:
        result = subprocess.run(
            actual,
            cwd=WORKSPACE,
            shell=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            timeout=timeout,
        )
        output = (
            (result.stdout or "") + (result.stderr or "")
        ).strip()
        output = output or f"exit_code={result.returncode}"

        if is_pip:
            log_package_install(command, output)

        return output

    except subprocess.TimeoutExpired:
        return f"ERROR: command timeout after {timeout}s"
    except Exception as exc:
        return f"ERROR: command failed: {exc}"


def rollback_action() -> str:
    try:
        result = subprocess.run(
            "git reset --hard HEAD^",
            cwd=WORKSPACE,
            shell=True,
            capture_output=True,
            text=True,
            timeout=120,
        )
        return (
            (result.stdout or "") + (result.stderr or "")
        ).strip()
    except Exception as exc:
        return f"ERROR: rollback failed: {exc}"


def search_web(query: str) -> str:
    if DDGS is None:
        return "ERROR: install ddgs"

    try:
        items = list(DDGS().text(query, max_results=6))
        if not items:
            return "No web results."

        return "\n\n".join(
            f"[{i}] {item.get('title', '')}\n"
            f"URL: {item.get('href', '')}\n"
            f"{item.get('body', '')}"
            for i, item in enumerate(items, 1)
        )
    except Exception as exc:
        return f"ERROR: web search failed: {exc}"


def index_project() -> str:
    return CodeIndexer().build()


def search_code(query: str) -> str:
    return CodeSearcher().search(query)


def hardware_status() -> str:
    parts = []

    try:
        import psutil

        memory = psutil.virtual_memory()
        parts.append(
            f"CPU={psutil.cpu_percent():.1f}% "
            f"RAM={memory.percent:.1f}% "
            f"{memory.used / 1024**3:.1f}/"
            f"{memory.total / 1024**3:.1f}GB"
        )
    except Exception as exc:
        parts.append(f"psutil={exc}")

    if platform.system().lower() == "windows":
        try:
            result = subprocess.run(
                (
                    "nvidia-smi --query-gpu=name,utilization.gpu,"
                    "memory.used,memory.total,temperature.gpu "
                    "--format=csv,noheader,nounits"
                ),
                shell=True,
                capture_output=True,
                text=True,
                timeout=10,
            )
            parts.append("GPU=" + (result.stdout or result.stderr).strip())
        except Exception as exc:
            parts.append(f"GPU={exc}")

    try:
        result = subprocess.run(
            ["ollama", "ps"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        parts.append(
            "OLLAMA:\n" + (result.stdout or result.stderr).strip()
        )
    except Exception as exc:
        parts.append(f"ollama={exc}")

    return "\n".join(parts)
