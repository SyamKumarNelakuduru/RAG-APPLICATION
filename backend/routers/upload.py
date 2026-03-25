from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from sqlalchemy.orm import Session
from pathlib import Path
from uuid import uuid4
from docx import Document
from sentence_transformers import SentenceTransformer
import re

from database import get_db
from models.document import Document as DocumentModel
from models.chunk import Chunk as ChunkModel

router = APIRouter()

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

embedding_model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")


def extract_text_from_docx(file_path: str) -> str:
    doc = Document(file_path)
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    return "\n".join(paragraphs)


def chunk_text_by_patient(text: str) -> list[str]:
    parts = text.split("---")
    chunks = [part.strip() for part in parts if part.strip()]
    return chunks


def extract_patient_fields(chunk: str) -> dict:
    data = {}

    match = re.search(r"Patient\s+(\d+)", chunk, re.IGNORECASE)
    if match:
        data["patient_number"] = int(match.group(1))

    match = re.search(r"Patient ID:\s*(P\d+)", chunk, re.IGNORECASE)
    if match:
        data["patient_id"] = match.group(1).strip()

    match = re.search(r"Condition:\s*(.*)", chunk, re.IGNORECASE)
    if match:
        data["condition"] = match.group(1).strip()

    match = re.search(r"Drug:\s*(.*)", chunk, re.IGNORECASE)
    if match:
        data["drug"] = match.group(1).strip()

    match = re.search(r"Dosage:\s*(.*)", chunk, re.IGNORECASE)
    if match:
        data["dosage"] = match.group(1).strip()

    match = re.search(r"Frequency:\s*(.*)", chunk, re.IGNORECASE)
    if match:
        data["frequency"] = match.group(1).strip()

    return data


@router.post("/upload")
def upload_file(file: UploadFile = File(...), db: Session = Depends(get_db)):
    print("STEP 1: entered /upload")

    if not file.filename:
        raise HTTPException(status_code=400, detail="No file selected.")

    if not file.filename.lower().endswith(".docx"):
        raise HTTPException(status_code=400, detail="Only .docx files are supported.")

    unique_name = f"{uuid4()}_{file.filename}"
    file_path = UPLOAD_DIR / unique_name

    try:
        print("STEP 2: saving uploaded file")
        with open(file_path, "wb") as buffer:
            buffer.write(file.file.read())

        print("STEP 3: extracting text from .docx")
        extracted_text = extract_text_from_docx(str(file_path))

        if not extracted_text.strip():
            raise HTTPException(status_code=400, detail="No text found in document.")

        print("\n==== EXTRACTED TEXT ====")
        print(extracted_text)

        print("STEP 4: chunking text by patient")
        chunks = chunk_text_by_patient(extracted_text)

        if not chunks:
            raise HTTPException(status_code=400, detail="No chunks generated from document.")

        print("\n==== GENERATED CHUNKS ====")
        for i, chunk in enumerate(chunks, 1):
            print(f"\n--- Chunk {i} ---")
            print(chunk)

        print("STEP 5: saving document record")
        db_document = DocumentModel(filename=file.filename)
        db.add(db_document)
        db.commit()
        db.refresh(db_document)

        print("STEP 6: generating embeddings and storing chunks")
        for idx, chunk_text in enumerate(chunks):
            embedding = embedding_model.encode(chunk_text).tolist()
            fields = extract_patient_fields(chunk_text)

            print(f"\n[DEBUG] Parsed fields for chunk {idx}:")
            print(fields)

            db_chunk = ChunkModel(
                document_id=db_document.id,
                chunk_index=idx,
                chunk_text=chunk_text,
                embedding=embedding,
                patient_number=fields.get("patient_number"),
                patient_id=fields.get("patient_id"),
                condition=fields.get("condition"),
                drug=fields.get("drug"),
                dosage=fields.get("dosage"),
                frequency=fields.get("frequency"),
            )
            db.add(db_chunk)

        db.commit()

        print("STEP 7: upload completed successfully")
        return {
            "message": "File uploaded, chunked, embedded, and stored successfully.",
            "document_id": db_document.id,
            "filename": file.filename,
            "num_chunks": len(chunks),
        }

    except HTTPException:
        raise

    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")