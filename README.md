# LocalForge Qwen Final Task-Driven Agent

Tek model: Qwen 2.5 Coder 7B.
Aynı model architect + planner + coder + debugger + tester + reviewer olarak çalışır.

## Zorunlu akış

Kullanıcı -> Qwen PLAN -> TASKS.md -> RAG -> Adım 1 -> TEST/FIX -> TASK_DONE -> Adım 2 -> ... -> DONE

TASKS.md oluşturulmadan hiçbir implementation komutu çalıştırılmaz.

WRITE protokolünde:
- PARAM = gerçek dosya
- CONTENT = gerçek kaynak kodu
- INSTRUCTION = kısa açıklama

Böylece talimatın kendisinin dosyaya yazılması engellenir.

## Terminal görünürlüğü

Her Qwen çağrısı, Qwen cevabı, STATE/COMMAND/PARAM/INSTRUCTION,
tool sonucu, test sonucu, hata sayacı, TASKS.md ve Ollama flush terminalde gösterilir.

## RAG

`rag/` altında:
- embeddings.py
- vector_store.py
- indexer.py
- search.py

50 satır chunk, ChromaDB persistent storage ve incremental file-hash indexing vardır.
Embedding modeli CPU'da tutulur; GPU VRAM'i Qwen için korunur.

## Çalıştırma

```bash
python main.py
```

Eksik paketler çalıştırılan Python interpreter'ına otomatik kurulur.

## Test

```bash
python -m pytest -q
```


## Plan parser hardening

Qwen can return a plan as `## 1. Task`, `1. Task`, `1) Task`, or canonical
`- [ ] Adım 1: Task`. The agent normalizes all supported forms into TASKS.md
before execution. This prevents a valid Qwen plan from being rejected as
“0 tasks”.
