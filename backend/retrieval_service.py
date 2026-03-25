import re
from sqlalchemy import text


def detect_patient_reference(query: str) -> str | None:
    """
    Detect whether the query is asking about a specific patient.
    Handles patterns like:
      - "Patient 1", "patient 36"
      - "P10001" (alphanumeric patient IDs)
    Returns the normalised reference string, or None if not found.
    """
    match = re.search(
        r"\b(patient\s+\d+|P\d{3,})\b",
        query,
        flags=re.IGNORECASE,
    )
    if not match:
        return None

    # Normalise spacing: "patient  1" -> "Patient 1"
    raw = match.group(1).strip()
    if re.match(r"^patient\s+\d+$", raw, flags=re.IGNORECASE):
        parts = raw.split()
        return f"{parts[0].capitalize()} {parts[1]}"

    return raw  # e.g. "P10001"


def retrieve_chunks_by_patient_exact(db, patient_reference: str) -> list[dict]:
    """
    Exact-match retrieval path: search chunk_text with ILIKE for the patient reference.
    Returns deduplicated chunks ordered by chunk_index.
    Falls back gracefully to an empty list if nothing is found.
    """
    print(f"[DEBUG] exact-match retrieval for patient: {patient_reference!r}")

    sql = text("""
        SELECT
            c.id,
            c.chunk_text,
            c.chunk_index,
            d.filename,
            0.0 AS distance
        FROM chunks c
        JOIN documents d ON c.document_id = d.id
        WHERE c.chunk_text ILIKE :pattern
        ORDER BY d.filename, c.chunk_index
    """)

    result = db.execute(sql, {"pattern": f"%{patient_reference}%"})
    rows = result.fetchall()

    chunks = [
        {
            "id": row.id,
            "chunk_text": row.chunk_text,
            "chunk_index": row.chunk_index,
            "filename": row.filename,
            "distance": float(row.distance),
        }
        for row in rows
    ]

    print(f"[DEBUG] exact-match chunks found: {len(chunks)}")
    return deduplicate_chunks(chunks)


def extract_unique_drugs(chunks: list[dict]) -> list[str]:
    unique_drugs: list[str] = []
    seen_drugs: set[str] = set()

    for chunk in chunks:
        chunk_text = chunk.get("chunk_text", "")
        if not isinstance(chunk_text, str):
            continue

        for line in chunk_text.splitlines():
            stripped_line = line.strip()
            if not stripped_line.lower().startswith("drug:"):
                continue

            drug_name = stripped_line.split(":", 1)[1].strip()
            if len(drug_name) < 3:
                continue

            normalized_name = drug_name.casefold()
            if normalized_name in seen_drugs:
                continue

            seen_drugs.add(normalized_name)
            unique_drugs.append(drug_name)

    return unique_drugs


def deduplicate_chunks(chunks: list[dict]) -> list[dict]:
    unique_chunks: list[dict] = []
    seen_keys: set[tuple[str | None, int | None]] = set()

    for chunk in chunks:
        chunk_key = (chunk.get("filename"), chunk.get("chunk_index"))
        if chunk_key in seen_keys:
            continue

        seen_keys.add(chunk_key)
        unique_chunks.append(chunk)

    return unique_chunks


def retrieve_top_chunks(db, query_embedding, top_k=5):
    sql = text("""
        SELECT
            c.id,
            c.chunk_text,
            c.chunk_index,
            d.filename,
            c.embedding <=> CAST(:query_embedding AS vector) AS distance
        FROM chunks c
        JOIN documents d ON c.document_id = d.id
        ORDER BY c.embedding <=> CAST(:query_embedding AS vector)
        LIMIT :top_k
    """)

    result = db.execute(
        sql,
        {
            "query_embedding": str(query_embedding),
            "top_k": top_k
        }
    )

    rows = result.fetchall()

    chunks = [
        {
            "id": row.id,
            "chunk_text": row.chunk_text,
            "chunk_index": row.chunk_index,
            "filename": row.filename,
            "distance": float(row.distance),
        }
        for row in rows
    ]

    return deduplicate_chunks(chunks)