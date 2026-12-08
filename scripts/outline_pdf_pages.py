"""Summarize physical pages with their first lines and apparent provision labels."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pymupdf


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        raise SystemExit("Usage: uv run python scripts/outline_pdf_pages.py <pdf-name>")
    matches = list((Path(__file__).resolve().parents[1] / "corpus").rglob(sys.argv[1]))
    if len(matches) != 1:
        raise SystemExit(f"Expected one matching PDF; found {len(matches)}")
    for number, page in enumerate(pymupdf.open(matches[0]), start=1):
        lines = [line.strip() for line in page.get_text().splitlines() if line.strip()]
        labels = []
        for line in lines:
            match = re.match(r"^(\d+(?:[A-Z])?(?:\.\d+)?\.)\s+", line)
            if match:
                labels.append(match.group(1))
        print(f"{number:>2}\t{len(page.get_text()):>4}\t{', '.join(labels[:10])}\t{' | '.join(lines[:2])[:170]}")


if __name__ == "__main__":
    main()
