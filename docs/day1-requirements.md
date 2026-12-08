# Cehpoint: Day 1 Requirements and Scope

## Purpose

Build a locally runnable internship-assessment prototype that answers research questions about Indian IT and data protection law from the four supplied legal PDFs. The system must show the supporting source text and PDF page so an associate can verify the answer.

## Functional requirements

1. Ingest each supplied PDF page by page without modifying the source file.
2. Retain stable document identity, original filename, page number, extracted text, and relevant provision metadata when it can be verified.
3. Retrieve relevant source passages for a question, with optional filtering to a source document.
4. Return passages with source wording, document identity, and one-based PDF page citations.
5. Distinguish supported questions from questions not supported by the available corpus; do not invent an answer, provision, wording, or citation.
6. Make the retrieval result inspectable so relevance and citations can be evaluated independently of answer generation.
7. Provide a simple local interface suitable for demonstrating a question, answer, and source citations.

## Non-functional requirements

- Local-first, reproducible setup on Windows with Python 3.12 and `uv`.
- Keep the architecture small and maintainable; use SQLite and a lexical retrieval baseline unless measured retrieval results justify added complexity.
- Preserve source PDF bytes and filenames; derived text and indexes are separate artifacts.
- Keep page references traceable to the original PDF's physical page numbering.
- Expose extraction failures and low-confidence source support rather than silently dropping them.
- Keep dependencies limited to components used by the prototype.
- Provide repeatable ingestion and retrieval evaluation commands and report measured results honestly.

## Explicit exclusions

- Production legal advice, attorney-client workflows, or a guarantee of legal completeness or currency.
- LLM answer generation, external paid APIs, or hosted inference during Day 2.
- OCR unless the source audit demonstrates that a needed PDF is scanned and OCR is essential.
- Web crawling, Firecrawl, Docker, distributed services, authentication, multi-user tenancy, and deployment infrastructure.
- Treating XML or API content as authoritative legal wording or as a citation source.
- Editing or replacing original PDFs.

## Definition of success

The assessment prototype is successful when a local user can ask a question, retrieve relevant text from the supplied corpus, inspect exact extracted wording with a verifiable one-based PDF page citation, and receive a clear unsupported response when the corpus does not support the question. Day 1 is complete only after the source audit, architecture, citation policy, and 40-question gold evaluation set are documented and checked against the actual PDFs. Day 2 is complete only after all four PDFs are ingested, chunks and retrieval are inspected, and the evaluation metrics are generated from that gold set.

## Assessment constraints and decisions pending source audit

- The PDFs are the authority for wording and citation. XML can identify candidate Act provision boundaries only after matching its structure against the PDF.
- The physical PDF page index is the citation baseline. Printed page labels, if present, are stored separately as display metadata and never substituted silently.
- Chunk granularity, extraction exclusions (such as repeated headers), and whether XML can guide provision splitting remain pending the source audit.
- BM25 is the proposed lexical baseline; it will be kept only if the corpus and gold-set evaluation make it adequate for the prototype.
