from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
import re

from database import SessionLocal
from services.embedding_service import generate_embedding

router = APIRouter()

TOP_K = 5
EMBEDDING_DIMENSION = 384


class SearchRequest(BaseModel):
    query: str


def detect_patient_numbers(query: str):
    matches = re.findall(r"\bpatient\s+(\d+)\b", query, re.IGNORECASE)
    return [int(num) for num in matches]


def detect_known_condition(query: str):
    known_conditions = [
        "Hypertension",
        "Type 2 Diabetes",
        "Thyroid Disorder",
        "Pain Management",
        "High Cholesterol",
        "Asthma",
        "Infection",
        "Depression",
    ]

    for condition in known_conditions:
        if condition.lower() in query.lower():
            return condition
    return None


def detect_known_drug(query: str):
    known_drugs = [
        "Sertraline", "Gabapentin", "Naproxen", "Albuterol", "Losartan",
        "Metformin", "Tramadol", "Azithromycin", "Ranitidine", "Acetaminophen",
        "Escitalopram", "Simvastatin", "Warfarin", "Omeprazole", "Lisinopril",
        "Ciprofloxacin", "Levothyroxine", "Ibuprofen", "Prednisone",
        "Fluoxetine", "Amlodipine", "Atorvastatin", "Pantoprazole",
        "Insulin Glargine"
    ]

    for drug in known_drugs:
        if drug.lower() in query.lower():
            return drug
    return None


@router.post("/search")
def search_chunks(body: SearchRequest):
    print("STEP 1: entered /search", flush=True)

    query_text = body.query.strip()
    if not query_text:
        raise HTTPException(status_code=422, detail="Query must not be empty.")

    patient_numbers = detect_patient_numbers(query_text)
    condition = detect_known_condition(query_text)
    drug = detect_known_drug(query_text)

    print(f"[DEBUG] patient_numbers: {patient_numbers}", flush=True)
    print(f"[DEBUG] condition: {condition}", flush=True)
    print(f"[DEBUG] drug: {drug}", flush=True)

    print("STEP 2: generating embedding", flush=True)
    try:
        query_vector = generate_embedding(query_text)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Embedding generation failed: {exc}",
        ) from exc

    if len(query_vector) != EMBEDDING_DIMENSION:
        raise HTTPException(
            status_code=500,
            detail=f"Query vector dimension mismatch: expected {EMBEDDING_DIMENSION}, got {len(query_vector)}",
        )

    vector_literal = "[" + ",".join(str(v) for v in query_vector) + "]"

    db = SessionLocal()

    try:
        # Case 1: single or multi-patient lookup
        if patient_numbers:
            sql = text("""
                SELECT
                    id,
                    document_id,
                    chunk_index,
                    chunk_text,
                    patient_number,
                    patient_id,
                    condition,
                    drug,
                    dosage,
                    frequency,
                    embedding <=> CAST(:query_embedding AS vector(384)) AS distance
                FROM chunks
                WHERE patient_number = ANY(:patient_numbers)
                ORDER BY distance ASC
                LIMIT :top_k
            """)

            rows = db.execute(
                sql,
                {
                    "query_embedding": vector_literal,
                    "patient_numbers": patient_numbers,
                    "top_k": TOP_K,
                }
            ).fetchall()

        # Case 2: condition-based lookup
        elif condition:
            sql = text("""
                SELECT
                    id,
                    document_id,
                    chunk_index,
                    chunk_text,
                    patient_number,
                    patient_id,
                    condition,
                    drug,
                    dosage,
                    frequency,
                    embedding <=> CAST(:query_embedding AS vector(384)) AS distance
                FROM chunks
                WHERE LOWER(condition) = LOWER(:condition)
                ORDER BY distance ASC
                LIMIT :top_k
            """)

            rows = db.execute(
                sql,
                {
                    "query_embedding": vector_literal,
                    "condition": condition,
                    "top_k": TOP_K,
                }
            ).fetchall()

        # Case 3: drug-based lookup
        elif drug:
            sql = text("""
                SELECT
                    id,
                    document_id,
                    chunk_index,
                    chunk_text,
                    patient_number,
                    patient_id,
                    condition,
                    drug,
                    dosage,
                    frequency,
                    embedding <=> CAST(:query_embedding AS vector(384)) AS distance
                FROM chunks
                WHERE LOWER(drug) = LOWER(:drug)
                ORDER BY distance ASC
                LIMIT :top_k
            """)

            rows = db.execute(
                sql,
                {
                    "query_embedding": vector_literal,
                    "drug": drug,
                    "top_k": TOP_K,
                }
            ).fetchall()

        # Case 4: fallback to vector search
        else:
            sql = text("""
                SELECT
                    id,
                    document_id,
                    chunk_index,
                    chunk_text,
                    patient_number,
                    patient_id,
                    condition,
                    drug,
                    dosage,
                    frequency,
                    embedding <=> CAST(:query_embedding AS vector(384)) AS distance
                FROM chunks
                WHERE embedding IS NOT NULL
                ORDER BY distance ASC
                LIMIT :top_k
            """)

            rows = db.execute(
                sql,
                {
                    "query_embedding": vector_literal,
                    "top_k": TOP_K,
                }
            ).fetchall()

    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Database search failed: {exc}",
        ) from exc
    finally:
        db.close()

    matches = [
        {
            "chunk_id": row.id,
            "document_id": row.document_id,
            "chunk_index": row.chunk_index,
            "chunk_text": row.chunk_text,
            "patient_number": row.patient_number,
            "patient_id": row.patient_id,
            "condition": row.condition,
            "drug": row.drug,
            "dosage": row.dosage,
            "frequency": row.frequency,
            "distance": float(row.distance),
        }
        for row in rows
    ]

    print(f"STEP 3: matches found = {len(matches)}", flush=True)

    return {
        "query": body.query,
        "patient_numbers": patient_numbers,
        "condition": condition,
        "drug": drug,
        "total_matches": len(matches),
        "matches": matches,
    }