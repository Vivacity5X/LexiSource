"""Validate ingested page records, source hashes, chunk text, and citations."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pymupdf
from sqlalchemy import select

from app.config import PROJECT_ROOT, SOURCES
from app.db import SessionLocal
from app.models import Chunk, ChunkEmbedding, Document, Page


def main() -> None:
    errors = []
    report = []
    with SessionLocal() as session:
        for source in SOURCES:
            path = PROJECT_ROOT / source.relative_path
            document = session.get(Document, source.id)
            if document is None:
                errors.append(f"{source.id}: missing document record")
                continue
            current_hash = hashlib.sha256(path.read_bytes()).hexdigest()
            if current_hash != document.sha256:
                errors.append(f"{source.id}: source PDF hash changed after ingestion")
            pdf = pymupdf.open(path)
            pages = list(
                session.scalars(
                    select(Page).where(Page.document_id == source.id).order_by(Page.page_number)
                )
            )
            if len(pages) != len(pdf) or document.pdf_page_count != len(pdf):
                errors.append(f"{source.id}: ingested page count does not match PDF")
            for index, (page_record, pdf_page) in enumerate(zip(pages, pdf), start=1):
                if page_record.page_number != index or page_record.text != pdf_page.get_text():
                    errors.append(f"{source.id}: page {index} text/page identity mismatch")
            chunks = list(
                session.scalars(
                    select(Chunk).where(Chunk.document_id == source.id).order_by(Chunk.chunk_index)
                )
            )
            embeddings = list(
                session.scalars(
                    select(ChunkEmbedding)
                    .join(Chunk, Chunk.id == ChunkEmbedding.chunk_id)
                    .where(Chunk.document_id == source.id)
                )
            )
            if len(embeddings) != len(chunks):
                errors.append(f"{source.id}: found embeddings for {len(embeddings)} of {len(chunks)} chunks")
            if any(embedding.model_name != "sentence-transformers/all-MiniLM-L6-v2" for embedding in embeddings):
                errors.append(f"{source.id}: unexpected embedding model in index")
            if any(len(embedding.vector) != 384 for embedding in embeddings):
                errors.append(f"{source.id}: embedding dimension mismatch")
            page_by_number = {page.page_number: page.text for page in pages}
            for chunk in chunks:
                if not chunk.page_numbers or any(page not in page_by_number for page in chunk.page_numbers):
                    errors.append(f"{source.id}: chunk {chunk.id} has missing page citation")
                    continue
                if chunk.page_start != min(chunk.page_numbers) or chunk.page_end != max(chunk.page_numbers):
                    errors.append(f"{source.id}: chunk {chunk.id} page bounds disagree with its page list")
                passage_pages = "\n\f\n".join(page_by_number[number] for number in chunk.page_numbers)
                if chunk.source_text not in passage_pages:
                    errors.append(f"{source.id}: chunk {chunk.id} text cannot be found in its cited pages")
            first_by_provision = {}
            for chunk in chunks:
                if chunk.provision_id is not None:
                    first_by_provision.setdefault(chunk.provision_id, chunk)
            for provision_id, chunk in first_by_provision.items():
                marker = re.compile(rf"^(?:\d+\s*\[)?{re.escape(provision_id)}\.", re.IGNORECASE)
                if not marker.match(chunk.source_text.lstrip()):
                    errors.append(
                        f"{source.id}: provision {provision_id} first chunk does not start at its PDF marker (pages {chunk.page_numbers})"
                    )
            report.append(
                {
                    "document_id": source.id,
                    "pdf_pages": len(pdf),
                    "page_records": len(pages),
                    "chunks": len(chunks),
                    "embeddings": len(embeddings),
                    "provision_chunks": sum(chunk.provision_id is not None for chunk in chunks),
                    "unique_provisions": len({chunk.provision_id for chunk in chunks if chunk.provision_id}),
                    "fallback_chunks": sum(chunk.provision_id is None for chunk in chunks),
                    "max_chunk_characters": max((len(chunk.source_text) for chunk in chunks), default=0),
                    "source_sha256": current_hash,
                }
            )
    if errors:
        raise SystemExit("Index validation failed:\n- " + "\n- ".join(errors))
    print("Index validation passed: PDFs are unchanged; each stored page matches extraction; chunk text appears on its cited pages.")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
