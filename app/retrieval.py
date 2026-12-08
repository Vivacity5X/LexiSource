"""Deterministic BM25 retrieval over persisted source chunks."""

from __future__ import annotations

import re

from rank_bm25 import BM25Okapi
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Chunk, Document

TOKEN = re.compile(r"(?u)\b[\w]+(?:['’][\w]+)?\b")


def tokenize(text: str) -> list[str]:
    return [token.casefold() for token in TOKEN.findall(text)]


def search(session: Session, query: str, top_k: int = 5, document_id: str | None = None) -> list[dict]:
    statement = select(Chunk, Document).join(Document, Chunk.document_id == Document.id)
    if document_id:
        statement = statement.where(Chunk.document_id == document_id)
    records = list(session.execute(statement.order_by(Chunk.document_id, Chunk.chunk_index)))
    if not records:
        return []
    tokenized_corpus = [tokenize(chunk.source_text) for chunk, _ in records]
    query_tokens = tokenize(query)
    if not query_tokens:
        return []
    bm25 = BM25Okapi(tokenized_corpus)
    scores = bm25.get_scores(query_tokens)
    ranked = sorted(
        range(len(records)),
        key=lambda index: (-float(scores[index]), records[index][0].document_id, records[index][0].chunk_index),
    )
    results = []
    for index in ranked[: max(1, min(top_k, 20))]:
        chunk, document = records[index]
        results.append(
            {
                "chunk_id": chunk.id,
                "document_id": chunk.document_id,
                "filename": document.filename,
                "title": document.title,
                "provision_id": chunk.provision_id,
                "provision_heading": chunk.provision_heading,
                "text": chunk.source_text,
                "pdf_pages": chunk.page_numbers,
                "score": float(scores[index]),
                "split_method": chunk.split_method,
            }
        )
    return results
