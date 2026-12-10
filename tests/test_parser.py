"""Legal-aware parser and section chunking checks."""

from app.chunking import MAX_CHARS, chunk_pages
from app.models import Page


def test_rule_parser_keeps_section_and_page_lineage():
    long_text = "Data Principals receive a notice before processing. " * 55
    source_text = (
        "Introductory text\n"
        "1. Notice\n"
        f"(1) {long_text}\n"
        "(2) The notice shall be available independently.\n"
        "2. Security\n"
        "A Data Fiduciary shall protect personal data."
    )
    page = Page(
        document_id="dpdp_rules_2025",
        page_number=7,
        printed_page=None,
        text=source_text,
        char_count=len(source_text),
        warnings=[],
    )

    chunks = chunk_pages("dpdp_rules_2025", [page])

    assert {chunk["provision_id"] for chunk in chunks} == {None, "1", "2"}
    assert all(chunk["page_numbers"] == [7] for chunk in chunks)
    assert all(len(chunk["source_text"]) <= MAX_CHARS for chunk in chunks)
    assert any("Notice" in chunk["source_text"] for chunk in chunks if chunk["provision_id"] == "1")


def test_rule_parser_falls_back_to_page_when_no_marker_exists():
    page = Page(
        document_id="dpdp_rules_2025",
        page_number=4,
        printed_page=None,
        text="A continuation paragraph with no provision marker.",
        char_count=49,
        warnings=[],
    )

    chunks = chunk_pages("dpdp_rules_2025", [page])

    assert len(chunks) == 1
    assert chunks[0]["provision_id"] is None
    assert chunks[0]["split_method"] == "page_fallback"
    assert chunks[0]["page_numbers"] == [4]
