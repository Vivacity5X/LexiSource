# Day 2 Grounded Retrieval Component Contracts

| Component | Purpose | Input | Output | Acceptance criteria |
|---|---|---|---|---|
| Dense index | Add local semantic similarity to the existing BM25 search | Persisted chunks and a CPU sentence-transformer | One normalized vector per chunk in SQLite | Model ID is recorded; vectors regenerate from the same chunk text; no remote inference is used. |
| Hybrid ranker | Combine lexical and semantic ranks without hand-picked boosts | Query plus candidate chunks | Reciprocal-rank-fused ranked hits with BM25 and cosine diagnostics | Top-k is deterministic, document filtering works, both component rankings are exposed. |
| Section chunk tuning | Keep retrieved passage size useful while preserving legal boundaries | Verified section/rule chunks | Smaller subchunks with the same provision ID and complete page lineage | Subchunks stay inside one legal provision; page citations match source page text. |
| Citation verifier | Ensure a citation maps to an indexed section and physical PDF page | Retrieved chunk ID and database records | Formatted, verified citation | Rejects missing document, provision, chunk, or page references. |
| Grounded response/refusal | Show source excerpts only when evidence is sufficient; otherwise abstain and show closest passages | Query, hybrid hits, calibrated semantic threshold | Extractive answer plus citations, or clear refusal plus closest sections | Returned text is copied from source chunks; each citation passes verification; evaluation reports false accepts and false refusals. |
| Day 2 report | Summarize work, learning, blockers, next-day plan, and time | Implemented work and measured evaluation | `docs/day2-report.md` | Simple English; includes actual metrics, links, and a clearly marked hours field if not supplied. |
