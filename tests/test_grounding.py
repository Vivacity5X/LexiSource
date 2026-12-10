"""Grounded-answer support and refusal behavior."""

from tests.helpers import add_sample_corpus


def _hit(document, chunk, semantic_score):
    return {
        "chunk_id": chunk.id,
        "document_id": document.id,
        "filename": document.filename,
        "title": document.title,
        "provision_id": chunk.provision_id,
        "provision_heading": chunk.provision_heading,
        "text": chunk.source_text,
        "pdf_pages": chunk.page_numbers,
        "semantic_score": semantic_score,
    }


def test_refuses_unsupported_query_and_shows_verified_closest_section(db_session, monkeypatch):
    from app import grounding

    document, _, chunk = add_sample_corpus(db_session)
    monkeypatch.setattr(grounding, "search", lambda *args, **kwargs: [_hit(document, chunk, 0.2)])

    result = grounding.grounded_response(db_session, "a question with no support", minimum_semantic_similarity=0.6)

    assert result["supported"] is False
    assert "could not verify" in result["answer"].lower()
    assert result["closest_sections"][0]["provision_id"] == "1"
    assert result["citations"] == ["[sample-rules.pdf, PDF p. 1, Rule 1]"]


def test_quotes_source_passage_when_semantic_support_clears_threshold(db_session, monkeypatch):
    from app import grounding

    document, _, chunk = add_sample_corpus(db_session)
    monkeypatch.setattr(grounding, "search", lambda *args, **kwargs: [_hit(document, chunk, 0.9)])

    result = grounding.grounded_response(db_session, "notice", minimum_semantic_similarity=0.6)

    assert result["supported"] is True
    assert "The Data Fiduciary shall provide a clear notice." in result["answer"]
    assert result["citations"] == ["[sample-rules.pdf, PDF p. 1, Rule 1]"]
