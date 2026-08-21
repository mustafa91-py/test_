from config import EMBEDDING_MODEL

class EmbeddingService:
    def __init__(self):
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError('sentence-transformers is required for RAG.') from exc
        self.model = SentenceTransformer(EMBEDDING_MODEL)
    def encode(self, texts):
        return self.model.encode(texts, normalize_embeddings=True, batch_size=64, show_progress_bar=False).tolist()
