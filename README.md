# LocalForge Qwen Master Agent

Tek model mimarisi: `qwen2.5-coder:7b-instruct`.
Aynı model mimar, planner, coder, debugger, tester ve reviewer olarak görev yapar.

RAG `rag/` altında ayrıdır: ChromaDB + sentence-transformers + 50 satırlık chunk + hash tabanlı incremental index.

`main.py` başlamadan önce `bootstrap.py` eksik paketleri o an kullanılan Python/Conda interpreter'ına otomatik kurar.

Çalıştır:
```bash
python main.py
```

Test:
```bash
python -m pytest -q
```
