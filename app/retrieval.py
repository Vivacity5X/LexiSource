"""Hybrid BM25 and local semantic retrieval over persisted source chunks."""

from __future__ import annotations

import re

from rank_bm25 import BM25Okapi
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.embeddings import encode_texts
from app.models import Chunk, ChunkEmbedding, Document

TOKEN = re.compile(r"(?u)\b[\w]+(?:['’][\w]+)?\b")
RRF_CONSTANT = 60


def tokenize(text: str) -> list[str]:
    return [token.casefold() for token in TOKEN.findall(text)]


def search(session: Session, query: str, top_k: int = 5, document_id: str | None = None) -> list[dict]:
    statement = (
        select(Chunk, Document, ChunkEmbedding)
        .join(Document, Chunk.document_id == Document.id)
        .join(ChunkEmbedding, ChunkEmbedding.chunk_id == Chunk.id)
    )
    if document_id:
        statement = statement.where(Chunk.document_id == document_id)
    records = list(session.execute(statement.order_by(Chunk.document_id, Chunk.chunk_index)))
    expected_chunks = session.scalar(
        select(func.count(Chunk.id)).where(Chunk.document_id == document_id)
        if document_id
        else select(func.count(Chunk.id))
    ) or 0
    if expected_chunks and len(records) != expected_chunks:
        raise RuntimeError(
            f"Hybrid index has {len(records)} of {expected_chunks} chunk embeddings; rerun scripts\\ingest.py."
        )
    if not records:
        return []
    tokenized_corpus = [tokenize(chunk.source_text) for chunk, _, _ in records]
    query_tokens = tokenize(query)
    if not query_tokens:
        return []
    bm25 = BM25Okapi(tokenized_corpus)
    bm25_scores = [float(score) for score in bm25.get_scores(query_tokens)]
    query_vector = encode_texts([query], local_files_only=True)[0]
    semantic_scores = [
        sum(a * b for a, b in zip(query_vector, embedding.vector))
        for _, _, embedding in records
    ]
    bm25_order = sorted(range(len(records)), key=lambda i: (-bm25_scores[i], records[i][0].document_id, records[i][0].chunk_index))
    semantic_order = sorted(range(len(records)), key=lambda i: (-semantic_scores[i], records[i][0].document_id, records[i][0].chunk_index))
    bm25_ranks = {index: rank for rank, index in enumerate(bm25_order, start=1)}
    semantic_ranks = {index: rank for rank, index in enumerate(semantic_order, start=1)}
    hybrid_scores = {
        index: 1 / (RRF_CONSTANT + bm25_ranks[index]) + 1 / (RRF_CONSTANT + semantic_ranks[index])
        for index in range(len(records))
    }
    ranked = sorted(
        range(len(records)),
        key=lambda index: (-hybrid_scores[index], records[index][0].document_id, records[index][0].chunk_index),
    )
    results = []
    for index in ranked[: max(1, min(top_k, 20))]:
        chunk, document, _ = records[index]
        results.append(
            {
                "chunk_id": chunk.id,
                "document_id": chunk.document_id,
                "filename": document.filename,
                "title": document.title,
                "document_type": document.document_type,
                "provision_id": chunk.provision_id,
                "provision_heading": chunk.provision_heading,
                "text": chunk.source_text,
                "pdf_pages": chunk.page_numbers,
                "score": float(hybrid_scores[index]),
                "bm25_score": bm25_scores[index],
                "semantic_score": semantic_scores[index],
                "bm25_rank": bm25_ranks[index],
                "semantic_rank": semantic_ranks[index],
                "split_method": chunk.split_method,
            }
        )
    return results
