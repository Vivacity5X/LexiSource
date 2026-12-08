# Cehpoint: Cited Legal Research Assistant

Local prototype for retrieving cited passages from the supplied Indian IT and data protection Acts and Rules. It uses PDF text as the wording and citation authority; supporting XML is used only for verified Act section metadata.

## Current milestone

- Day 1 requirements, source audit, architecture, and checked 40-question evaluation set are in `docs/`.
- Day 2 builds page-preserving PDF ingestion, legal-aware chunking, BM25 search, and retrieval evaluation.
- LLM answer generation and the full frontend are outside Day 2.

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

The API exposes `GET /health`, `GET /documents`, and `POST /search`. Search accepts a JSON body such as:

```json
{"query": "What must a Data Fiduciary do after a personal data breach?", "top_k": 3}
```

Each hit includes extracted source text, the original filename, provision metadata where verified, one-based physical PDF page numbers, and its BM25 score. See `docs/day2-evaluation-report.md` for measured performance and limitations.
