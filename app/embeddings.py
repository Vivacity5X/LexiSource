"""Local CPU sentence embeddings for hybrid retrieval."""

from __future__ import annotations

from sentence_transformers import SentenceTransformer

from app.config import EMBEDDING_MODEL

_MODEL: SentenceTransformer | None = None


def load_model(*, local_files_only: bool = True) -> SentenceTransformer:
    """Load the pinned model locally; ingestion may download it on first use."""
    global _MODEL
    if _MODEL is None:
        _MODEL = SentenceTransformer(
        EMBEDDING_MODEL,
        device="cpu",
        local_files_only=local_files_only,
        )
    return _MODEL


def encode_texts(texts: list[str], *, local_files_only: bool) -> list[list[float]]:
    if not texts:
        return []
    model = load_model(local_files_only=local_files_only)
    vectors = model.encode(
        texts,
        batch_size=32,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return [[float(value) for value in vector] for vector in vectors]
