from __future__ import annotations

from config import RAG_TOP_K
from .embeddings import encode
from .vector_store import VectorStore


class CodeSearcher:
    def __init__(self):
        self.store = VectorStore()

    def search(self, query: str, top_k: int = RAG_TOP_K) -> str:
        try:
            vector = encode([query])[0]
            result = self.store.query(vector, max(1, top_k))
        except Exception as exc:
            return f"ERROR: semantic search failed: {exc}"

        documents_outer = result.get("documents") or []
        metadatas_outer = result.get("metadatas") or []
        distances_outer = result.get("distances") or []

        documents = documents_outer[0] if documents_outer else []
        metadatas = metadatas_outer[0] if metadatas_outer else []
        distances = distances_outer[0] if distances_outer else []

        output = []
        for i, document in enumerate(documents or []):
            metadata = metadatas[i] if i < len(metadatas or []) else {}
            if not isinstance(metadata, dict):
                metadata = {}

            distance = distances[i] if i < len(distances or []) else "?"
            output.append(
                f"[{i + 1}] {metadata.get('path', '(unknown)')} "
                f"lines {metadata.get('start_line', '?')}-"
                f"{metadata.get('end_line', '?')} "
                f"distance={distance}\n{document}"
            )

        return "\n\n".join(output) if output else "No semantic code match."
