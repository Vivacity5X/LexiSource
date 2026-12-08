"""Extract all supplied PDFs and build the local provision-aware chunk store."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select

from app.chunking import chunk_pages
from app.db import SessionLocal, init_db
from app.ingestion import ingest_all
from app.models import Chunk, Page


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
            session.add_all([Chunk(**chunk) for chunk in chunks])
            report["chunks"] = len(chunks)
            report["provision_chunks"] = sum(chunk["provision_id"] is not None for chunk in chunks)
            report["fallback_chunks"] = sum(chunk["provision_id"] is None for chunk in chunks)
        session.commit()
    print(json.dumps(reports, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
