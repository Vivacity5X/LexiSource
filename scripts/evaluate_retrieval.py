"""Evaluate hybrid retrieval against the checked Day 1 gold set."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Chunk, Document
from app.retrieval import search

ROOT = Path(__file__).resolve().parents[1]


def expected_ids(provision: str) -> set[str]:
    range_match = re.search(r"(\d+)\s*[–-]\s*(\d+)", provision)
    if range_match:
        return {str(number) for number in range(int(range_match.group(1)), int(range_match.group(2)) + 1)}
    match = re.search(r"(?:section|sections|rule)\s+(\d+[A-Za-z]?)", provision, re.IGNORECASE)
    return {match.group(1).upper()} if match else set()


def balanced_threshold(scored: list[tuple[bool, float]]) -> dict[str, float]:
    values = sorted({score for _, score in scored})
    candidates = [values[0] - 1e-9, *values, values[-1] + 1e-9]
    best = None
    for threshold in candidates:
        tp = sum(label and score >= threshold for label, score in scored)
        fn = sum(label and score < threshold for label, score in scored)
        tn = sum(not label and score < threshold for label, score in scored)
        fp = sum(not label and score >= threshold for label, score in scored)
        sensitivity = tp / (tp + fn) if tp + fn else 0.0
        specificity = tn / (tn + fp) if tn + fp else 0.0
        result = {"threshold": threshold, "balanced_accuracy": (sensitivity + specificity) / 2,
                  "sensitivity": sensitivity, "specificity": specificity}
        if best is None or (result["balanced_accuracy"], threshold) > (best["balanced_accuracy"], best["threshold"]):
            best = result
    return best or {"threshold": 0.0, "balanced_accuracy": 0.0, "sensitivity": 0.0, "specificity": 0.0}


def main() -> None:
    dataset = json.loads((ROOT / "docs" / "day1-evaluation.json").read_text(encoding="utf-8"))
    items = dataset["questions"]
    answerable = [item for item in items if item["answerable"]]
    unsupported = [item for item in items if not item["answerable"]]
    rows = []
    threshold_scores = []
    with SessionLocal() as session:
        chunk_count = session.scalar(select(Chunk.id).limit(1))
        if chunk_count is None:
            raise SystemExit("No chunks are indexed. Run `uv run python scripts\\ingest.py` first.")
        indexed_documents = session.scalars(select(Document)).all()
        if len(indexed_documents) != 4:
            raise SystemExit(f"Expected 4 ingested documents; found {len(indexed_documents)}")
        for item in items:
            hits = search(session, item["question"], top_k=3)
            ids = expected_ids(item["expected_provision"] or "")
            for hit in hits:
                hit["expected_provision_match"] = bool(
                    item["answerable"]
                    and hit["document_id"] == item["expected_source"]
                    and hit["provision_id"] in ids
                )
                hit["expected_page_overlap"] = bool(
                    item["answerable"]
                    and hit["document_id"] == item["expected_source"]
                    and set(hit["pdf_pages"]).intersection(item["expected_pages"])
                )
                hit["expected_citation_match"] = bool(
                    hit["expected_provision_match"] and hit["expected_page_overlap"]
                )
            top_score = hits[0]["score"] if hits else 0.0
            top_semantic_score = max((hit["semantic_score"] for hit in hits), default=-1.0)
            threshold_scores.append((item["answerable"], top_semantic_score))
            rows.append(
                {
                    "id": item["id"],
                    "question": item["question"],
                    "answerable": item["answerable"],
                    "expected_source": item["expected_source"],
                    "expected_provision": item["expected_provision"],
                    "expected_pages": item["expected_pages"],
                    "top_score": top_score,
                    "top_semantic_score": top_semantic_score,
                    "hits": [
                        {
                            "document_id": hit["document_id"],
                            "provision_id": hit["provision_id"],
                            "pdf_pages": hit["pdf_pages"],
                            "score": hit["score"],
                            "bm25_score": hit["bm25_score"],
                            "semantic_score": hit["semantic_score"],
                            "bm25_rank": hit["bm25_rank"],
                            "semantic_rank": hit["semantic_rank"],
                            "provision_match": hit["expected_provision_match"],
                            "page_overlap": hit["expected_page_overlap"],
                            "citation_match": hit["expected_citation_match"],
                        }
                        for hit in hits
                    ],
                }
            )

    def metric(items_subset, predicate):
        return sum(predicate(row) for row in items_subset) / len(items_subset) if items_subset else 0.0

    relevant_ranks = []
    for row in rows:
        if not row["answerable"]:
            continue
        rank = next((i for i, hit in enumerate(row["hits"], start=1) if hit["provision_match"]), None)
        if rank:
            relevant_ranks.append(1 / rank)

    supported_rows = [row for row in rows if row["answerable"]]
    unsupported_rows = [row for row in rows if not row["answerable"]]
    threshold = balanced_threshold(
        [(row["answerable"], row["top_semantic_score"]) for row in rows]
    )
    refused_rows = [
        row for row in rows if row["top_semantic_score"] < threshold["threshold"]
    ]
    supported_refusals = [row for row in refused_rows if row["answerable"]]
    unsupported_refusals = [row for row in refused_rows if not row["answerable"]]
    metrics = {
        "answerable_questions": len(answerable),
        "unsupported_questions": len(unsupported),
        "recall_at_3": metric(supported_rows, lambda row: any(hit["provision_match"] for hit in row["hits"])),
        "mrr_at_3": sum(relevant_ranks) / len(answerable) if answerable else 0.0,
        "expected_document_accuracy_at_1": metric(supported_rows, lambda row: bool(row["hits"] and row["hits"][0]["document_id"] == row["expected_source"])),
        "expected_document_accuracy_at_3": metric(supported_rows, lambda row: any(hit["document_id"] == row["expected_source"] for hit in row["hits"])),
        "provision_accuracy_at_1": metric(supported_rows, lambda row: bool(row["hits"] and row["hits"][0]["provision_match"])),
        "provision_accuracy_at_3": metric(supported_rows, lambda row: any(hit["provision_match"] for hit in row["hits"])),
        "citation_page_accuracy_at_1": metric(supported_rows, lambda row: bool(row["hits"] and row["hits"][0]["page_overlap"])),
        "citation_page_accuracy_at_3": metric(supported_rows, lambda row: any(hit["page_overlap"] for hit in row["hits"])),
        "citation_accuracy_at_1": metric(supported_rows, lambda row: bool(row["hits"] and row["hits"][0]["citation_match"])),
        "citation_accuracy_at_3": metric(supported_rows, lambda row: any(hit["citation_match"] for hit in row["hits"])),
        "overall_refusal_rate": len(refused_rows) / len(rows) if rows else 0.0,
        "unsupported_refusal_rate": len(unsupported_refusals) / len(unsupported_rows) if unsupported_rows else 0.0,
        "supported_false_refusal_rate": len(supported_refusals) / len(supported_rows) if supported_rows else 0.0,
        "unsupported_acceptance_rate": (len(unsupported_rows) - len(unsupported_refusals)) / len(unsupported_rows) if unsupported_rows else 0.0,
        "refusal_counts": {
            "all_refused": len(refused_rows),
            "supported_refused": len(supported_refusals),
            "unsupported_refused": len(unsupported_refusals),
            "unsupported_total": len(unsupported_rows),
            "supported_total": len(supported_rows),
        },
        "unsupported_top_semantic_score_mean": sum(row["top_semantic_score"] for row in unsupported_rows) / len(unsupported_rows) if unsupported_rows else 0.0,
        "calibration_only_semantic_threshold": threshold,
        "threshold_caveat": "Threshold is fitted on this same 40-item gold set; it is a calibration diagnostic, not independent validation.",
    }
    report = {"metrics": metrics, "questions": rows}
    output = ROOT / "docs" / "day2-evaluation-report.json"
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    print(f"Per-question report: {output.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
