"""FastAPI retrieval endpoints for the local legal-source prototype."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select

from app.auth import mount_auth, validate_auth_config
from app.citations import verify_and_format
from app.db import SessionLocal, engine, init_db
from app.evaluation import mount_evaluation
from app.grounding import grounded_response
from app.library import mount_library
from app.models import Document
from app.retrieval import search


@asynccontextmanager
async def lifespan(_app: FastAPI):
    validate_auth_config()
    init_db()
    yield


app = FastAPI(
    title="LexiSource: Cited Legal Research Assistant",
    description="Local retrieval over supplied Indian IT and data protection legal PDFs",
    version="0.3.0rc1",
    lifespan=lifespan,
)
mount_library(app)
mount_evaluation(app)
mount_auth(app)


class SearchRequest(BaseModel):
    query: str = Field(min_length=3, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=20)
    document_id: str | None = Field(default=None, min_length=1, max_length=80)

    @field_validator("query")
    @classmethod
    def query_must_contain_non_whitespace(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 3:
            raise ValueError("query must contain at least 3 non-whitespace characters")
        return normalized

    @field_validator("document_id")
    @classmethod
    def document_id_must_not_be_blank(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("document_id cannot be blank")
        return normalized


class AskRequest(SearchRequest):
    """Grounded-answer request; support threshold stays server-controlled."""


@app.get("/health")
def health_check():
    with engine.connect() as connection:
        connection.exec_driver_sql("SELECT 1")
    return {"status": "healthy", "application": "LexiSource", "version": "0.3.0rc1"}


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
        try:
            hits = search(session, request.query, request.top_k, request.document_id)
            for hit in hits:
                hit["citation"] = verify_and_format(session, hit)
                hit["citation_verified"] = True
        except RuntimeError as error:
            raise HTTPException(status_code=503, detail=str(error)) from error
        except ValueError as error:
            raise HTTPException(status_code=500, detail=f"Citation validation failed: {error}") from error
        return {"query": request.query, "count": len(hits), "results": hits}


@app.post("/ask")
def ask_documents(request: AskRequest):
    with SessionLocal() as session:
        if request.document_id and session.get(Document, request.document_id) is None:
            raise HTTPException(status_code=404, detail="Unknown document_id")
        try:
            response = grounded_response(
                session,
                request.query,
                request.top_k,
                request.document_id,
            )
        except RuntimeError as error:
            raise HTTPException(status_code=503, detail=str(error)) from error
        except ValueError as error:
            raise HTTPException(status_code=500, detail=f"Citation validation failed: {error}") from error
        return {"query": request.query, **response}
