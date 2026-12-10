"""Citation validation checks for indexed document, page, and provision IDs."""

import pytest

from app.citations import verify_and_format
from tests.helpers import add_sample_corpus


def test_formats_verified_source_rule_and_physical_page(db_session):
    document, _, chunk = add_sample_corpus(db_session)

    citation = verify_and_format(
        db_session,
        {"chunk_id": chunk.id, "document_id": document.id, "pdf_pages": [1]},
    )

    assert citation == "[sample-rules.pdf, PDF p. 1, Rule 1]"


@pytest.mark.parametrize(
    "hit",
    [
        {"chunk_id": 999, "document_id": "sample_rules", "pdf_pages": [1]},
        {"chunk_id": 1, "document_id": "another_document", "pdf_pages": [1]},
        {"chunk_id": 1, "document_id": "sample_rules", "pdf_pages": [2]},
    ],
)
def test_rejects_missing_or_mismatched_citation_records(db_session, hit):
    _, _, chunk = add_sample_corpus(db_session)
    if hit["chunk_id"] == 1:
        hit["chunk_id"] = chunk.id

    with pytest.raises(ValueError):
        verify_and_format(db_session, hit)
