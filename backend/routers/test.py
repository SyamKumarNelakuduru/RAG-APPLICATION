from fastapi import APIRouter, HTTPException

from services.embedding_service import generate_embedding

router = APIRouter()


@router.get("/test-embedding")
def test_embedding():
    sample_text = "This is a test chunk for my RAG application."

    try:
        vector = generate_embedding(sample_text)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Embedding generation failed: {exc}") from exc

    return {
        "status": "ok",
        "vector_length": len(vector),
        "first_5_values": vector[:5],
    }
