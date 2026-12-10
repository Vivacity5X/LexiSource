"""Factories for small synthetic corpus records used by tests."""

from __future__ import annotations

from app.models import Chunk, Document, Page


def add_sample_corpus(session):
    document = Document(
        id="sample_rules",
        filename="sample-rules.pdf",
        relative_path="corpus/sample-rules.pdf",
        title="Sample Rules",
        document_type="rules",
        source_version="test fixture",
        sha256="0" * 64,
        pdf_page_count=1,
        pdf_metadata={},
    )
    page_text = "1. Notice. The Data Fiduciary shall provide a clear notice."
    page = Page(
        document_id=document.id,
        page_number=1,
        printed_page=None,
        text=page_text,
        char_count=len(page_text),
        warnings=[],
    )
    chunk = Chunk(
        document_id=document.id,
        chunk_index=0,
        provision_id="1",
        provision_heading="Notice",
        source_text=page_text,
        page_start=1,
        page_end=1,
        page_numbers=[1],
        split_method="verified_marker",
    )
    session.add_all([document, page, chunk])
    session.flush()
    return document, page, chunk
