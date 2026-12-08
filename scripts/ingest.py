"""Extract all supplied PDFs and build the local provision-aware chunk store."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select

from app.chunking import chunk_pages
from app.db import SessionLocal, init_db
from app.embeddings import encode_texts
from app.ingestion import ingest_all
from app.models import Chunk, ChunkEmbedding, Page


def main() -> None:
    init_db()
    with SessionLocal() as session:
        reports = ingest_all(session)
        for report in reports:
            document_id = report["document_id"]
            pages = list(
                session.scalars(
                    select(Page).where(Page.document_id == document_id).order_by(Page.page_number)
                )
            )
            chunks = chunk_pages(document_id, pages)
            session.execute(delete(Chunk).where(Chunk.document_id == document_id))
            records = [Chunk(**chunk) for chunk in chunks]
            session.add_all(records)
            session.flush()
            vectors = encode_texts([chunk.source_text for chunk in records], local_files_only=False)
            session.add_all(
                [ChunkEmbedding(chunk_id=chunk.id, model_name="sentence-transformers/all-MiniLM-L6-v2", vector=vector)
                 for chunk, vector in zip(records, vectors, strict=True)]
            )
            report["chunks"] = len(chunks)
            report["embeddings"] = len(vectors)
            report["provision_chunks"] = sum(chunk["provision_id"] is not None for chunk in chunks)
            report["fallback_chunks"] = sum(chunk["provision_id"] is None for chunk in chunks)
        session.commit()
    print(json.dumps(reports, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
