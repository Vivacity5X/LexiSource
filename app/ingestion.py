"""Page-preserving extraction and persistence for the supplied PDFs."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pymupdf
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import PROJECT_ROOT, SOURCES
from app.models import Chunk, ChunkEmbedding, Document, Page


def _printed_page(text: str) -> str | None:
    for line in text.splitlines()[:8]:
        candidate = line.strip()
        if re.fullmatch(r"\d{1,3}", candidate):
            return candidate
    return None


def extract_pdf(path: Path) -> tuple[list[dict], dict, str]:
    content_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    pdf = pymupdf.open(path)
    pages = []
    for index, page in enumerate(pdf, start=1):
        text = page.get_text()
        warnings = []
        if len(text.strip()) < 40:
            warnings.append("low_text")
        if "\ufffd" in text:
            warnings.append("replacement_character")
        if page.get_images() and len(text.strip()) < 200:
            warnings.append("image_with_little_text_manual_review")
        pages.append(
            {
                "page_number": index,
                "printed_page": _printed_page(text),
                "text": text,
                "char_count": len(text),
                "warnings": warnings,
            }
        )
    return pages, pdf.metadata or {}, content_hash


def ingest_all(session: Session) -> list[dict[str, object]]:
    reports = []
    for source in SOURCES:
        path = PROJECT_ROOT / source.relative_path
        if not path.is_file():
            raise FileNotFoundError(f"Source PDF not found: {source.relative_path}")
        page_rows, pdf_metadata, content_hash = extract_pdf(path)
        session.execute(
            delete(ChunkEmbedding).where(
                ChunkEmbedding.chunk_id.in_(
                    select(Chunk.id).where(Chunk.document_id == source.id)
                )
            )
        )
        session.execute(delete(Chunk).where(Chunk.document_id == source.id))
        session.execute(delete(Page).where(Page.document_id == source.id))
        document = session.get(Document, source.id)
        if document is None:
            document = Document(id=source.id, filename=path.name, relative_path=source.relative_path)
            session.add(document)
        document.filename = path.name
        document.relative_path = source.relative_path
        document.title = source.title
        document.document_type = source.document_type
        document.source_version = source.source_version
        document.sha256 = content_hash
        document.pdf_page_count = len(page_rows)
        document.pdf_metadata = {key: value for key, value in pdf_metadata.items() if value is not None}
        session.flush()
        session.add_all([Page(document_id=source.id, **row) for row in page_rows])
        session.commit()
        reports.append(
            {
                "document_id": source.id,
                "filename": path.name,
                "pages": len(page_rows),
                "sha256": content_hash,
                "low_text_pages": [row["page_number"] for row in page_rows if "low_text" in row["warnings"]],
                "warning_pages": [row["page_number"] for row in page_rows if row["warnings"]],
            }
        )
    return reports
