from __future__ import annotations

import hashlib
import os
from pathlib import Path

from config import (
    WORKSPACE,
    CODE_CHUNK_LINES,
    INDEX_EXTENSIONS,
    EXCLUDED_DIRS,
)
from db_manager import get_file_cache, set_file_cache
from .embeddings import encode
from .vector_store import VectorStore


class CodeIndexer:
    def __init__(self):
        self.store = VectorStore()

    @staticmethod
    def rel(path: Path) -> str:
        return os.path.relpath(path, WORKSPACE).replace("\\", "/")

    @staticmethod
    def file_hash(path: Path) -> str:
        hasher = hashlib.sha256()
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                hasher.update(block)
        return hasher.hexdigest()

    def iter_files(self):
        for path in Path(WORKSPACE).rglob("*"):
            if not path.is_file():
                continue
            if path.name in {"agent_memory.db", "TASKS.md", "FINAL_REPORT.md"}:
                continue
            if path.suffix.lower() not in INDEX_EXTENSIONS:
                continue
            if any(part in EXCLUDED_DIRS for part in path.parts):
                continue
            yield path

    def chunks(self, path: Path):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except Exception:
            return []

        result = []
        for start in range(0, len(lines), CODE_CHUNK_LINES):
            end = min(len(lines), start + CODE_CHUNK_LINES)
            text = "\n".join(lines[start:end]).strip()
            if text:
                result.append((start + 1, end, text))
        return result

    def index_file(self, path: Path) -> bool:
        rel_path = self.rel(path)
        file_hash = self.file_hash(path)
        marker = f"__rag_hash__:{rel_path}"

        if get_file_cache(marker, file_hash) is not None:
            return False

        self.store.delete_file(rel_path)

        chunks = self.chunks(path)
        if chunks:
            documents = [chunk[2] for chunk in chunks]
            vectors = encode(documents)
            ids = []
            metadatas = []

            for start, end, _ in chunks:
                chunk_id = hashlib.sha1(
                    f"{rel_path}:{start}:{end}:{file_hash}".encode()
                ).hexdigest()
                ids.append(chunk_id)
                metadatas.append(
                    {
                        "path": rel_path,
                        "start_line": start,
                        "end_line": end,
                        "file_hash": file_hash,
                        "language": path.suffix.lower().lstrip("."),
                    }
                )

            self.store.add(ids, documents, metadatas, vectors)

        set_file_cache(marker, file_hash, "indexed")
        return True

    def build(self) -> str:
        changed = 0
        scanned = 0

        for path in self.iter_files():
            scanned += 1
            try:
                changed += int(self.index_file(path))
            except Exception as exc:
                print(f"[RAG ERROR] {path}: {exc}", flush=True)

        return (
            f"RAG indexed: changed={changed}, "
            f"scanned={scanned}, vectors={self.store.count()}"
        )
