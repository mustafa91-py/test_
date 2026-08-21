import time
from rag.indexer import CodeIndexer

indexer = CodeIndexer()
print("[RAG WATCHER] started", flush=True)

while True:
    try:
        print(indexer.build(), flush=True)
    except Exception as exc:
        print("[RAG WATCHER ERROR]", exc, flush=True)
    time.sleep(5)
