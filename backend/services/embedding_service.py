"""Local embedding service using sentence-transformers.

This module provides a reusable singleton-style model instance plus helper
functions for generating single and batch embeddings.
"""

from sentence_transformers import SentenceTransformer

MODEL_NAME = "all-MiniLM-L6-v2"
EMBEDDING_DIMENSION = 384

# Load the model once at import time so each request can reuse the same in-memory
# model instance. This avoids repeated disk/model initialization overhead.
_MODEL = SentenceTransformer(MODEL_NAME)


def _validate_embedding_dimension(vector: list[float]) -> None:
    """Ensure an embedding vector matches the configured dimension."""
    if len(vector) != EMBEDDING_DIMENSION:
        raise ValueError(
            f"Expected embedding dimension {EMBEDDING_DIMENSION}, got {len(vector)}"
        )


def generate_embedding(text: str) -> list[float]:
    """Generate one embedding vector for a single text input."""
    embedding = _MODEL.encode(text).tolist()
    _validate_embedding_dimension(embedding)
    return embedding


def generate_embeddings(texts: list[str]) -> list[list[float]]:
    """Generate embedding vectors for multiple text inputs.

    We use the same model for both document chunks and user queries so both are
    projected into the same vector space, which is required for cosine/dot-product
    similarity search to be meaningful.
    """
    embeddings = _MODEL.encode(texts).tolist()

    for index, vector in enumerate(embeddings):
        try:
            _validate_embedding_dimension(vector)
        except ValueError as exc:
            raise ValueError(f"Invalid embedding at index {index}: {exc}") from exc

    return embeddings
