# Cehpoint: Cited Legal Research Assistant

Local prototype for retrieving cited passages from the supplied Indian IT and data protection Acts and Rules. It uses PDF text as the wording and citation authority; supporting XML is used only for verified Act section metadata.

## Current milestone

- Day 1 requirements, source audit, architecture, and checked 40-question evaluation set are in `docs/`.
- Day 2 adds page-preserving ingestion, section-aware chunking, hybrid BM25/semantic retrieval, verified citations, and grounded extractive answers with refusal.
- Day 3 adds a searchable source library and section tree, persistent research threads with pinned citations, and a printable research note.
- The checked 40-question evaluation set with expected source sections is in `docs/day1-evaluation.json`; the Day 3 report is in `docs/day3-report.md`.

## Environment

Use Python 3.12 and `uv`. Do not edit PDFs under `corpus/`.

```powershell
uv sync
uv run python scripts\audit_sources.py
uv run python scripts\ingest.py
uv run python scripts\validate_index.py
uv run python scripts\validate_gold_set.py
uv run python scripts\evaluate_retrieval.py
uv run uvicorn app.main:app --reload
```

The first ingestion downloads `sentence-transformers/all-MiniLM-L6-v2`; retrieval then uses the locally cached model. Run `uv run python scripts\ingest.py` again after changing sources or chunking.

Open `http://127.0.0.1:8000/` for the library browser. The API exposes `GET /health`, `GET /documents`, `GET /api/library/tree`, `POST /search`, `POST /ask`, and persistent `/api/threads` endpoints. Search accepts a JSON body such as:

```json
{"query": "What must a Data Fiduciary do after a personal data breach?", "top_k": 3}
```

Each search hit includes extracted source text, the original filename, provision metadata where verified, one-based physical PDF page numbers, and BM25, semantic, and fused scores. `/ask` returns source excerpts with verified citations or refuses and lists the closest sections. It is extractive and does not generate legal advice. See `docs/day2-evaluation-report.md` for measured performance and limitations.
