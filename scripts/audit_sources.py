"""Inspect supplied PDFs for page-level text extraction coverage and layout risks."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pymupdf


def audit_pdf(path: Path) -> dict[str, object]:
    document = pymupdf.open(path)
    pages: list[dict[str, object]] = []
    table_pages = {0, len(document) // 2, max(0, len(document) - 1)}
    representative_pages = {0, len(document) // 2, max(0, len(document) - 1)}
    repeated_edges: dict[str, int] = {}
    for index, page in enumerate(document):
        text = page.get_text()
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        for edge in (lines[0], lines[-1]) if lines else ():
            repeated_edges[edge] = repeated_edges.get(edge, 0) + 1
        pages.append(
            {
                "page": index + 1,
                "characters": len(text),
                "blocks": len(page.get_text("blocks")),
                "images": len(page.get_images()),
                "tables_detected": len(page.find_tables().tables) if index in table_pages else None,
                "first_line": lines[0][:100] if lines else "",
                "last_line": lines[-1][:100] if lines else "",
                "sample": " ".join(text.split())[:260] if index in representative_pages else None,
            }
        )
    return {
        "file": str(path),
        "pdf_pages": len(document),
        "metadata": document.metadata,
        "low_text_pages": [page["page"] for page in pages if page["characters"] < 40],
        "repeated_edge_lines": [
            {"line": line, "pages": count}
            for line, count in sorted(repeated_edges.items(), key=lambda item: -item[1])
            if count >= 3
        ][:12],
        "page_character_counts": [page["characters"] for page in pages],
        "representative_pages": [page for page in pages if page["sample"] is not None],
    }


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    corpus = Path(__file__).resolve().parents[1] / "corpus"
    reports = [audit_pdf(path) for path in sorted(corpus.rglob("*.pdf"))]
    print(json.dumps(reports, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
