# Cehpoint: Day 1 Architecture

## High-level design

```mermaid
flowchart LR
    PDF[Original PDFs, read-only] --> ING[Page extractor]
    XML[Act XML, metadata only] --> MAP[Verified heading map]
    ING --> PAGE[Page records]
    MAP --> CHUNK[Legal-aware chunker]
    PAGE --> CHUNK
    CHUNK --> DB[(SQLite: documents, pages, chunks)]
    Q[Associate question] --> API[FastAPI search API]
    API --> RET[BM25 retrieval]
    RET --> DB
    RET --> RESP[Ranked source passages + page citations]
```

Day 2 ends at retrieval. There is no LLM answer generation or completed frontend in scope for that milestone. A later answer layer can be added only after retrieval and citation behavior is measured.

## Component responsibilities

| Component | Responsibility |
|---|---|
| Configuration | Resolve corpus/database paths from settings; keep original PDFs read-only. |
| PDF extractor | Extract each physical page separately with PyMuPDF; capture page number, text, metadata, extraction warnings, and source hash. |
| Provision mapper/chunker | Split Act PDFs at verified section headings; split Rules PDFs at verified rule headings. Preserve a chunk's provision ID and every physical page it spans. Use page-bounded fallback chunks when heading detection fails. |
| SQLite repository | Persist document, page, and chunk records and support deterministic reload/re-ingestion. |
| Retriever | Tokenize the corpus and rank with BM25; support top-k and document filter. Return source text, identity, page list, provision label, and raw score. No unmeasured boosts. |
| FastAPI | Provide health, document listing, and search endpoints. Do not generate legal conclusions. |
| Evaluation runner | Load the gold questions and compute Recall@3, MRR, expected-document accuracy, provision accuracy, and page accuracy. |

## Data flow

1. Inventory PDFs without rewriting or relocating them; calculate a SHA-256 digest for provenance.
2. Extract and store text by one-based physical PDF page. Store printed page labels separately when detected.
3. For the two Acts only, use XML section numbers/headings as candidate split metadata after confirming the heading in the paired PDF. Never ingest XML summary wording as legislation.
4. For Rules, identify numbered rule headings directly in PDF text. If a boundary is ambiguous, fall back to paragraph/page-bounded chunks and mark the split method.
5. Build chunks with exact extracted source text, document identity, provision/rule ID if verified, and the full set of physical pages touched.
6. Build the BM25 corpus from chunk text. Search returns the original extracted passage and citation metadata, not rewritten text.
7. Evaluate retrieval separately from any future answer-generation layer.

## Proposed folder structure

```text
app/
  main.py                 # FastAPI app and routes
  config.py               # Existing settings entry point
  db.py                   # SQLite engine/session
  models.py               # SQLAlchemy tables
  schemas.py              # Request/response models
  ingestion.py            # PDF extraction and persistence
  chunking.py             # Provision/rule and fallback chunking
  retrieval.py            # BM25 index and query
corpus/
  acts/                    # Supplied originals; do not modify
  rules/                   # Supplied originals; do not modify
  structured_sources/      # Supporting XML; not legal source text
storage/                   # Local SQLite database and generated index
scripts/                   # Audits, ingestion, evaluation commands
tests/                     # Focused extraction/chunk/retrieval checks
docs/                      # Requirements, source audit, architecture, gold set
```

This retains the existing `app`, `corpus`, `storage`, `scripts`, and `tests` locations. Existing `src/` is currently empty; keep a single importable package under `app/` rather than maintaining two competing package roots.

## Low-level design and database

SQLite with SQLAlchemy is sufficient for the four local documents. Tables:

- `documents`: `id` (stable slug primary key), `filename`, `relative_path`, `title`, `document_type`, `source_version`, `sha256`, `pdf_page_count`, `ingested_at`.
- `pages`: `id`, `document_id` (FK), `pdf_page` (one-based physical index), `printed_page` (nullable), `text`, `char_count`, `extraction_status`, `warnings`; unique `(document_id, pdf_page)`.
- `chunks`: `id`, `document_id` (FK), `provision_id` (nullable), `provision_heading` (nullable), `chunk_index`, `text`, `page_start`, `page_end`, `page_numbers_json`, `split_method`, `source_hash`; index `(document_id, provision_id)`.

BM25 is built in memory from ordered chunk rows at startup/after ingestion. SQLite remains the source of truth; the in-memory index is reproducible. No persistent embedding/vector database is needed.

```mermaid
erDiagram
    DOCUMENTS ||--o{ PAGES : contains
    DOCUMENTS ||--o{ CHUNKS : defines
    DOCUMENTS {
        string id PK
        string filename
        string relative_path
        string sha256
        int pdf_page_count
    }
    PAGES {
        int id PK
        string document_id FK
        int pdf_page
        string printed_page
        text text
        string extraction_status
    }
    CHUNKS {
        int id PK
        string document_id FK
        string provision_id
        text text
        int page_start
        int page_end
        string split_method
    }
```

## API plan

- `GET /health` — existing route; report application/storage readiness.
- `GET /documents` — list indexed source metadata and page counts.
- `POST /search` — request `{query, top_k, document_id?}`; return ordered hits with `chunk_id`, exact extracted text, `document_id`, original filename, provision/rule ID and heading where verified, `pdf_pages[]`, and BM25 score. Restrict `top_k` to a small validated range.

Ingestion and evaluation are repeatable local CLI commands, not public API mutations. Day 2 does not add an answer endpoint.

## Retrieval, citations, and unsupported questions

- Baseline: BM25 over provision-aware chunks; lowercase and tokenize without removing legal identifiers, section numbers, negations, or amendment markers.
- No arbitrary ranking boosts. Keep the search score visible for diagnostics and determine any threshold only from the gold evaluation.
- Citation object: source document ID + original filename + one-based physical PDF page number(s) + provision/rule identifier only when verified in the PDF. Printed Gazette page is optional display metadata.
- Citation pages cover every page containing the returned chunk. If a chunk spans a page break, cite the complete page list, not just its first page.
- Retrieval cannot prove legal support by itself. For the Day 2 retrieval prototype, low-support queries return a clear no-relevant-source result using a threshold selected on evaluation data. A future generated answer must be limited to retrieved passages and abstain when no passage supports it.
- Do not emit a provision heading, wording, or citation from XML/API material unless independently verified in the original PDF.

## Evaluation and test strategy

Use the 40-item gold set in `docs/day1-evaluation.json`. For answerable items, measure Recall@3, MRR, expected-document accuracy, exact expected-provision retrieval, and cited-page overlap. For unanswerable items, measure abstention separately; they do not receive fabricated expected provisions or pages. Add focused checks for page count/text coverage, PDF immutability/hash stability, provision/page linkage, filtering, deterministic ranking, and unsupported-query behavior. Report failures and inspect examples; do not tune on the held-out questions without recording it.

## Finalized Day 1 decisions

| Decision | Choice | Basis |
|---|---|---|
| Environment | Python 3.12 via `uv`; preserve `uv.lock` | Already configured and user preference. |
| PDF extraction | PyMuPDF, page-by-page | All four PDFs expose selectable text; OCR is not currently justified. |
| Legal text source | Supplied PDFs only | XML summaries are not reliable verbatim text; IT Act XML/PDF has a material version conflict. |
| Metadata | Separate document, page, and chunk records | Preserves identity and auditable page mapping. |
| Chunking | Verified Act section / Rules rule boundary; page-bounded fallback | Matches legal structure while retaining page lineage. |
| Retrieval | BM25 first; no embeddings unless gold evaluation shows a measured need | Small local corpus and lexical baseline is explainable. |
| Citation | Original file + one-based physical PDF pages + verified provision ID | Unambiguous and directly checkable. |
| Persistence | SQLite via SQLAlchemy | Local and sufficient for this prototype. |
| Answering | Retrieval only through Day 2 | Separates retrieval/citation validation from later LLM behavior. |
