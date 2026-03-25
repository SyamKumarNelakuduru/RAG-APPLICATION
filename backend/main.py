"""
RAG Backend — FastAPI application entry point.

Upload logic lives in routers/upload.py.
ORM models live in models/.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from database import engine, Base
from models.document import Document
from models.chunk import Chunk

from routers.upload import router as upload_router
from routers.test import router as test_router
from routers.search import router as search_router
from routers.ask import router as ask_router

# Create tables from SQLAlchemy models
Base.metadata.create_all(bind=engine)

app = FastAPI(title="RAG Backend", version="1.0.0")

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4200"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(upload_router)
app.include_router(test_router)
app.include_router(search_router)
app.include_router(ask_router)


# ── Health / utility endpoints ────────────────────────────────────────────────
@app.get("/")
def home():
    return {"message": "Backend running"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/db-check")
def db_check():
    with engine.connect() as conn:
        result = conn.execute(text("SELECT 1")).scalar()
    return {"database": "connected", "result": result}