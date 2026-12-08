"""Validate gold-set schema, answerability, and cited PDF page bounds."""

from __future__ import annotations

import json
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
DOCUMENTS = {
    "dpdp_act_2023": ROOT / "corpus" / "acts" / "dpdp act 2023.pdf",
    "it_act_2000": ROOT / "corpus" / "acts" / "it_act_2000_updated.pdf",
    "dpdp_rules_2025": ROOT / "corpus" / "rules" / "DPDP_Rules_2025_English_only.pdf",
    "it_intermediary_rules": ROOT / "corpus" / "rules" / "IT intermediary.pdf",
}


def main() -> None:
    dataset = json.loads((ROOT / "docs" / "day1-evaluation.json").read_text(encoding="utf-8"))
    questions = dataset["questions"]
    ids = [item["id"] for item in questions]
    errors: list[str] = []
    if len(questions) != 40:
        errors.append(f"Expected 40 questions, found {len(questions)}")
    if len(ids) != len(set(ids)):
        errors.append("Question IDs are not unique")
    answerable = [item for item in questions if item["answerable"]]
    unsupported = [item for item in questions if not item["answerable"]]
    if (len(answerable), len(unsupported)) != (32, 8):
        errors.append(f"Expected 32 answerable and 8 unsupported; found {len(answerable)} and {len(unsupported)}")

    opened = {document_id: pymupdf.open(path) for document_id, path in DOCUMENTS.items()}
    for item in questions:
        if item["answerable"]:
            document_id = item["expected_source"]
            if document_id not in opened:
                errors.append(f"{item['id']}: unknown expected source {document_id!r}")
                continue
            pdf = opened[document_id]
            pages = item["expected_pages"]
            if not pages or min(pages) < 1 or max(pages) > len(pdf):
                errors.append(f"{item['id']}: invalid PDF page reference {pages}")
            if not item["expected_provision"]:
                errors.append(f"{item['id']}: answerable item lacks expected provision")
            if pages and all(len(pdf[page - 1].get_text().strip()) < 40 for page in pages):
                errors.append(f"{item['id']}: all cited pages have unexpectedly little text")
            if pages and item["expected_provision"]:
                cited_text = " ".join(pdf[page - 1].get_text() for page in pages)
                expected = item["expected_provision"]
                if expected == "sections 11–14":
                    anchors = [f"{number}." for number in range(11, 15)]
                    matched = all(anchor in cited_text for anchor in anchors)
                elif expected == "sections 16–17":
                    matched = "16." in cited_text and "17." in cited_text
                else:
                    number = expected.split()[1].split("(")[0].rstrip(".,")
                    matched = f"{number}." in cited_text
                    if "(" in expected:
                        clause = expected.rsplit("(", 1)[-1].split(")", 1)[0]
                        matched = f"({clause})" in cited_text
                if not matched:
                    errors.append(f"{item['id']}: expected provision marker not found on cited page(s) {pages}")
        elif item["expected_source"] is not None or item["expected_provision"] is not None or item["expected_pages"]:
            errors.append(f"{item['id']}: unsupported item must not contain an expected source/provision/page")

    if errors:
        raise SystemExit("Gold-set validation failed:\n- " + "\n- ".join(errors))
    print(f"Gold set valid: {len(questions)} questions ({len(answerable)} answerable, {len(unsupported)} unsupported).")
    print("All referenced physical PDF pages exist and contain extractable text.")


if __name__ == "__main__":
    main()
