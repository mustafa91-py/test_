from __future__ import annotations

from config import CHROMA_DIR, CHROMA_COLLECTION


class VectorStore:
    def __init__(self):
        try:
            import chromadb
        except ImportError as exc:
            raise RuntimeError(
                "chromadb is not installed. "
                "Restart LocalForge so bootstrap.py can install it."
            ) from exc

        self.client = chromadb.PersistentClient(path=CHROMA_DIR)
        self.collection = self.client.get_or_create_collection(
            name=CHROMA_COLLECTION,
            metadata={"hnsw:space": "cosine"},
        )

    def ids_for_file(self, rel_path):
        result = self.collection.get(where={"path": rel_path}, include=[])
        return result.get("ids", [])

    def delete_file(self, rel_path):
        ids = self.ids_for_file(rel_path)
        if ids:
            self.collection.delete(ids=ids)

    def add(self, ids, documents, metadatas, embeddings):
        self.collection.add(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
            embeddings=embeddings,
        )

    def query(self, embedding, n_results):
        return self.collection.query(
            query_embeddings=[embedding],
            n_results=n_results,
            include=["documents", "metadatas", "distances"],
        )

    def count(self):
        return self.collection.count()
