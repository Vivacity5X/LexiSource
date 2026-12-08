"""FastAPI retrieval endpoints for the local legal-source prototype."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.db import SessionLocal, engine, init_db
from app.models import Document
from app.retrieval import search

app = FastAPI(
    title="Cehpoint: Cited Legal Research Assistant",
    description="Local retrieval over supplied Indian IT and data protection legal PDFs",
    version="0.2.0",
)


class SearchRequest(BaseModel):
    query: str = Field(min_length=3, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=20)
    document_id: str | None = None


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/health")
def health_check():
    with engine.connect() as connection:
        connection.exec_driver_sql("SELECT 1")
    return {"status": "healthy", "application": "Cehpoint", "version": "0.2.0"}


@app.get("/documents")
def list_documents():
    with SessionLocal() as session:
        documents = session.scalars(select(Document).order_by(Document.id)).all()
        return [
            {
                "document_id": document.id,
                "filename": document.filename,
                "title": document.title,
                "document_type": document.document_type,
                "source_version": document.source_version,
                "pdf_page_count": document.pdf_page_count,
            }
            for document in documents
        ]


@app.post("/search")
def search_documents(request: SearchRequest):
    with SessionLocal() as session:
        if request.document_id and session.get(Document, request.document_id) is None:
            raise HTTPException(status_code=404, detail="Unknown document_id")
        hits = search(session, request.query, request.top_k, request.document_id)
        return {"query": request.query, "count": len(hits), "results": hits}
