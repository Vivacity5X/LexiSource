"""Compare XML Act section labels and summaries with the supplied Act PDFs."""

from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pymupdf


def normalize(value: str) -> str:
    return " ".join(re.sub(r"[^\w]+", " ", value.casefold()).split())


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def audit(xml_path: Path, pdf_path: Path) -> dict[str, object]:
    root = ET.parse(xml_path).getroot()
    sections = [element for element in root.iter() if local_name(element.tag) == "section"]
    pages = pymupdf.open(pdf_path)
    page_texts = [page.get_text() for page in pages]
    all_pdf_text = normalize(" ".join(page_texts))
    heading_matches = 0
    summary_exact_matches = 0
    samples = []
    for section in sections:
        children = {local_name(child.tag): child for child in section}
        number = " ".join(children.get("num", ET.Element("num")).itertext()).strip()
        heading = " ".join(children.get("heading", ET.Element("heading")).itertext()).strip()
        summary = " ".join(children.get("content", ET.Element("content")).itertext()).strip()
        heading_in_pdf = bool(heading and normalize(heading) in all_pdf_text)
        summary_exact = bool(summary and normalize(summary) in all_pdf_text)
        heading_matches += heading_in_pdf
        summary_exact_matches += summary_exact
        if number in {"2", "5", "6", "8", "9", "43A", "66A", "69A", "79"}:
            samples.append(
                {
                    "number": number,
                    "heading": heading,
                    "heading_verbatim_match_anywhere": heading_in_pdf,
                    "summary_verbatim_match_anywhere": summary_exact,
                    "summary_sample": summary[:180],
                }
            )
    return {
        "xml": str(xml_path),
        "pdf": str(pdf_path),
        "section_count": len(sections),
        "heading_matches": heading_matches,
        "heading_match_rate": round(heading_matches / len(sections), 3) if sections else 0,
        "summary_exact_matches": summary_exact_matches,
        "summary_exact_match_rate": round(summary_exact_matches / len(sections), 3) if sections else 0,
        "sample_sections": samples,
    }


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    root = Path(__file__).resolve().parents[1] / "corpus"
    pairs = [
        (
            root / "structured_sources" / "the-digital-personal-data-protection-act-2023.xml",
            root / "acts" / "dpdp act 2023.pdf",
        ),
        (
            root / "structured_sources" / "the-information-technology-act-2000.xml",
            root / "acts" / "it_act_2000_updated.pdf",
        ),
    ]
    print(json.dumps([audit(xml_path, pdf_path) for xml_path, pdf_path in pairs], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
