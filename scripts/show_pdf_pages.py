"""Display selected physical PDF pages for manual source-grounded verification."""

from __future__ import annotations

import sys
from pathlib import Path

import pymupdf


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 3:
        raise SystemExit("Usage: uv run python scripts/show_pdf_pages.py <pdf-name> <page> [page ...]")
    matches = list((Path(__file__).resolve().parents[1] / "corpus").rglob(sys.argv[1]))
    if len(matches) != 1:
        raise SystemExit(f"Expected one matching PDF; found {len(matches)}")
    document = pymupdf.open(matches[0])
    for raw_page in sys.argv[2:]:
        page_number = int(raw_page)
        if not 1 <= page_number <= len(document):
            raise SystemExit(f"Page {page_number} outside 1..{len(document)}")
        print(f"\n--- {matches[0].name}, PDF page {page_number} ---")
        print(document[page_number - 1].get_text())


if __name__ == "__main__":
    main()
