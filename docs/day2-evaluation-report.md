# Day 2 Retrieval Evaluation

Generated with `uv run python scripts/evaluate_retrieval.py` from the four indexed PDFs and the 40-question Day 1 gold set (32 answerable, 8 unsupported). Retrieval combines BM25 keyword ranks and local `all-MiniLM-L6-v2` semantic ranks with reciprocal rank fusion (RRF, constant 60). The gold questions omit target section numbers.

## Results

| Metric | Result | Definition |
|---|---:|---|
| Recall@3 | 30/32 (93.8%) | At least one of the top three hits matches the expected document and provision. |
| MRR@3 | 0.750 | Reciprocal rank of the first expected document/provision hit; misses score zero. |
| Expected document accuracy@1 | 30/32 (93.8%) | Top hit is from the expected PDF. |
| Expected document accuracy@3 | 32/32 (100%) | Expected PDF occurs in the top three. |
| Provision accuracy@1 | 19/32 (59.4%) | Top hit matches the expected provision in the expected PDF. |
| Provision accuracy@3 | 30/32 (93.8%) | A top-three hit matches the expected provision in the expected PDF. |
| Citation page accuracy@1 | 21/32 (65.6%) | Top hit includes at least one expected physical PDF page. |
| Citation page accuracy@3 | 32/32 (100%) | A top-three hit includes at least one expected physical PDF page. |

Per-question hits, BM25 and semantic scores/ranks, provisions, and page ranges are in `day2-evaluation-report.json`.

## Refusal calibration

The best balanced-accuracy threshold on this same gold set is semantic cosine similarity **0.5537** (84.4% sensitivity, 87.5% specificity; balanced accuracy 85.9%). The `/ask` endpoint uses this threshold and returns a refusal with closest verified sections below it. On these 40 examples, this threshold refuses 5 of 32 answerable questions and accepts 1 of 8 unsupported questions. The result is only an in-sample calibration diagnostic; it needs review on held-out questions before production use.

## Misses and limits

Two answerable questions had no relevant provision in the top three: `DPDP-ACT-05` (section 8, Data Fiduciary duties) and `DPDP-RULES-01` (rule 3, notice). Thirteen supported questions had a wrong page in the top result even though the correct page appeared elsewhere in the top three. Hybrid retrieval improves top-three recall over the prior BM25 baseline (90.6% to 93.8%) but top-one provision accuracy is lower (71.9% to 59.4%). Rank fusion and chunking still need tuning against more examples.

Answers are extractive: the service quotes source sentences from retrieved chunks and includes a citation only after checking that the chunk, document, provision, and physical PDF pages exist in the indexed corpus. It does not generate legal analysis or infer a legal conclusion. The supplied IT Act PDF has a 2018 metadata date, and source currency and amendment coverage still need legal review.

## Validation

- Four PDFs, 108 physical pages, 355 chunks, and 355 local embeddings are indexed; chunk text and page lineage were checked against the PDFs.
- The index validator checks source hashes, extracted page text, embedding coverage and dimensions, chunk provenance, and verified section markers.
- `/search` citations are verified before they are returned. `/ask` was checked for a supported query and an unsupported query that returns closest sections.
- This report measures retrieval and refusal behavior only; it is not a legal accuracy or production readiness assessment.
