"""Show provision chunks for relevant gold-set retrieval failures."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Chunk

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    report = json.loads((ROOT / "docs" / "day2-evaluation-report.json").read_text(encoding="utf-8"))
    failed = [
        row for row in report["questions"]
        if row["answerable"] and not any(hit["provision_match"] for hit in row["hits"])
    ]
    with SessionLocal() as session:
        for row in failed:
            print(f"\n{row['id']} expected {row['expected_source']} {row['expected_provision']} pages={row['expected_pages']}")
            print("Question:", next(item["question"] for item in json.loads((ROOT / "docs" / "day1-evaluation.json").read_text(encoding="utf-8"))["questions"] if item["id"] == row["id"]))
            matching = list(
                session.scalars(
                    select(Chunk).where(
                        Chunk.document_id == row["expected_source"],
                        Chunk.provision_id.in_([str(value) for value in range(1, 45)] + ["3A", "6A", "43A", "52A", "69A", "70A", "79A", "4A"]),
                    ).order_by(Chunk.chunk_index)
                )
            )
            provision = row["expected_provision"].split()[1].split("(")[0].rstrip(".,")
            for chunk in matching:
                if chunk.provision_id == provision:
                    print(f"Expected chunk: pages={chunk.page_numbers}, chars={len(chunk.source_text)}; {' '.join(chunk.source_text.split())[:420]}")
            print("Top 3:", [(hit["document_id"], hit["provision_id"], hit["pdf_pages"], round(hit["score"], 3)) for hit in row["hits"]])


if __name__ == "__main__":
    main()
