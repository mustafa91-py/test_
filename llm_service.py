from __future__ import annotations

import requests

from config import (
    OLLAMA_URL,
    MODEL,
    CONTEXT_SIZE,
    TEMPERATURE,
    NUM_GPU,
    NUM_THREAD,
    KEEP_ALIVE,
)

session = requests.Session()


def _batch_size(prompt: str) -> int:
    size = len(prompt)
    if size < 8000:
        return 192
    if size < 18000:
        return 128
    return 64


def ask_agent(
    prompt: str,
    max_tokens: int = 4096,
    ctx: int | None = None,
    timeout: int = 900,
) -> str:
    """
    Single Qwen master-agent call.

    ctx is intentionally supported because main.py controls context size
    dynamically for planning, summaries, and normal execution.
    """
    if ctx is None:
        ctx = CONTEXT_SIZE

    payload = {
        "model": MODEL,
        "prompt": prompt,
        "stream": False,
        "keep_alive": KEEP_ALIVE,
        "options": {
            "num_predict": max_tokens,
            "num_ctx": ctx,
            "temperature": TEMPERATURE,
            "num_gpu": NUM_GPU,
            "num_thread": NUM_THREAD,
            "num_batch": _batch_size(prompt),
        },
    }

    try:
        response = session.post(
            OLLAMA_URL,
            json=payload,
            timeout=timeout,
        )
        response.raise_for_status()
        data = response.json()

        if data.get("error"):
            return f"[ERROR] {data['error']}"

        return data.get("response", "").strip()

    except requests.RequestException as exc:
        return f"[CONNECTION ERROR] {exc}"
    except Exception as exc:
        return f"[LLM ERROR] {exc}"


def unload_agent() -> str:
    try:
        response = session.post(
            OLLAMA_URL,
            json={
                "model": MODEL,
                "prompt": "",
                "stream": False,
                "keep_alive": 0,
            },
            timeout=60,
        )
        response.raise_for_status()
        return f"UNLOADED {MODEL}"
    except Exception as exc:
        return f"UNLOAD ERROR: {exc}"
