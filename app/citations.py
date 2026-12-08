"""Verify source citations against indexed documents, provisions, and PDF pages."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Chunk, Document, Page


def _page_label(pages: list[int]) -> str:
    if not pages:
        raise ValueError("A citation must contain at least one PDF page")
    pages = sorted(set(pages))
    groups: list[str] = []
    start = previous = pages[0]
    for page in pages[1:]:
        if page == previous + 1:
            previous = page
            continue
        groups.append(str(start) if start == previous else f"{start}–{previous}")
        start = previous = page
    groups.append(str(start) if start == previous else f"{start}–{previous}")
    prefix = "PDF p." if len(pages) == 1 else "PDF pp."
    return f"{prefix} {', '.join(groups)}"


def verify_and_format(session: Session, hit: dict) -> str:
    """Return a citation only after resolving its chunk, provision, and pages."""
    chunk = session.get(Chunk, hit.get("chunk_id"))
    if chunk is None or chunk.document_id != hit.get("document_id"):
        raise ValueError("Citation chunk does not exist in the indexed corpus")
    document = session.get(Document, chunk.document_id)
    if document is None:
        raise ValueError("Citation document does not exist in the indexed corpus")

    cited_pages = sorted(set(hit.get("pdf_pages", [])))
    if cited_pages != chunk.page_numbers or any(page < 1 or page > document.pdf_page_count for page in cited_pages):
        raise ValueError("Citation page range does not match the indexed chunk")
    existing_pages = set(
        session.scalars(
            select(Page.page_number).where(
                Page.document_id == document.id,
                Page.page_number.in_(cited_pages),
            )
        )
    )
    if existing_pages != set(cited_pages):
        raise ValueError("One or more cited PDF pages are absent from the corpus")

    provision_label = ""
    if chunk.provision_id is not None:
        provision_exists = session.scalar(
            select(Chunk.id)
            .where(Chunk.document_id == document.id, Chunk.provision_id == chunk.provision_id)
            .limit(1)
        )
        if provision_exists is None:
            raise ValueError("Cited section or rule does not exist in the indexed corpus")
        kind = "Section" if document.document_type == "act" else "Rule"
        provision_label = f", {kind} {chunk.provision_id}"
    return f"[{document.filename}, {_page_label(cited_pages)}{provision_label}]"
