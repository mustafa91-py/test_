from __future__ import annotations

from config import EMBEDDING_MODEL

_MODEL = None


def get_model():
    global _MODEL
    if _MODEL is None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError(
                "sentence-transformers is not installed. "
                "Restart LocalForge so bootstrap.py can install it."
            ) from exc
        # Keep embeddings on CPU to protect RTX 4070 VRAM.
        _MODEL = SentenceTransformer(EMBEDDING_MODEL, device="cpu")
    return _MODEL


def encode(texts):
    return get_model().encode(
        texts,
        normalize_embeddings=True,
        batch_size=64,
        show_progress_bar=False,
    ).tolist()
