from config import CHROMA_DIR, CHROMA_COLLECTION

class VectorStore:
    def __init__(self):
        try:
            import chromadb
        except ImportError as exc:
            raise RuntimeError('chromadb is required for RAG.') from exc
        self.client = chromadb.PersistentClient(path=CHROMA_DIR)
        self.collection = self.client.get_or_create_collection(
            name=CHROMA_COLLECTION, metadata={'hnsw:space': 'cosine'}
        )
    def ids_for_file(self, path):
        return self.collection.get(where={'path': path}, include=[]).get('ids', [])
    def delete_file(self, path):
        ids = self.ids_for_file(path)
        if ids:
            self.collection.delete(ids=ids)
    def add(self, ids, docs, metas, vectors):
        self.collection.add(ids=ids, documents=docs, metadatas=metas, embeddings=vectors)
    def query(self, vector, n):
        return self.collection.query(query_embeddings=[vector], n_results=n, include=['documents','metadatas','distances'])
    def count(self):
        return self.collection.count()
