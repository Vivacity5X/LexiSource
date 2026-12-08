# Day 2 Component Contracts and Acceptance Criteria

Day 2 implements ingestion and retrieval only. Each component is reviewed against its contract before the next one is integrated.

| Component | Purpose | Input | Expected output | Acceptance criteria |
|---|---|---|---|---|
| Project foundation | Keep local configuration, paths, DB, and app imports predictable | Repository settings and supplied corpus | Configured SQLite database and CLI/app entry points | Runs under Python 3.12 with `uv`; source paths resolve from project root; originals are read-only; no external services. |
| PDF extraction | Preserve source content with page lineage | Four PDF files | Document metadata and one record per physical page | All 4 PDFs discovered; original filename/hash/page count recorded; every page represented; low-text/extraction warnings reported; re-ingestion is deterministic. |
| Legal-aware chunking | Create retrievable passages without losing provision/page identity | Extracted page records and verified XML headings for Acts | Chunks with provision/rule ID when verified and a complete page list | Exact source text retained; no chunk crosses unrelated verified provisions; uncertain boundaries fall back to page chunks; all chunks cite valid pages. |
| Retrieval | Return relevant passages for a query | Query, top-k, optional document ID | Ordered BM25 hits with source text, document, pages, provision, and score | Top-k and filtering work; deterministic ordering; no invented text or ranking bonuses; source identifiers resolve. |
| Evaluation | Measure retrieval against Day 1 gold set | Gold questions and indexed corpus | Metrics and per-question hit report | Calculates Recall@3, MRR, expected-document, provision, and page accuracy; unsupported items counted separately; failures are inspectable. |

No answer-generation model or complete frontend is included.
