from __future__ import annotations
import requests
from config import OLLAMA_URL, MODEL, CONTEXT_SIZE, TEMPERATURE, NUM_GPU, NUM_THREAD, KEEP_ALIVE

_session = requests.Session()

def ask_agent(prompt: str, max_tokens: int = 4096, timeout: int = 900) -> str:
    payload = {'model':MODEL,'prompt':prompt,'stream':False,'keep_alive':KEEP_ALIVE,'options':{
        'num_predict':max_tokens,'num_ctx':CONTEXT_SIZE,'temperature':TEMPERATURE,
        'num_gpu':NUM_GPU,'num_thread':NUM_THREAD,'num_batch':128 if len(prompt)<18000 else 64}}
    try:
        r=_session.post(OLLAMA_URL,json=payload,timeout=timeout)
        r.raise_for_status(); d=r.json()
        return f"[ERROR] {d['error']}" if d.get('error') else d.get('response','').strip()
    except requests.RequestException as e: return f'[CONNECTION ERROR] {e}'
    except Exception as e: return f'[LLM ERROR] {e}'

def unload_agent() -> str:
    try:
        r=_session.post(OLLAMA_URL,json={'model':MODEL,'prompt':'','stream':False,'keep_alive':0},timeout=60)
        r.raise_for_status(); return f'UNLOADED {MODEL}'
    except Exception as e: return f'UNLOAD ERROR: {e}'
