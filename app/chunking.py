"""Provision-aware chunking with page-bounded fallback."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass

from app.config import PROJECT_ROOT
from app.models import Page

MAX_CHARS = 1600
MARKER = re.compile(r"(?m)^[ \t]*(?:\d+\s*\[)?(?P<number>\d{1,3}[A-Za-z]?)\.[ \t]+")
LEGAL_SUBDIVISION = re.compile(r"(?m)^[ \t]*(?:\(\d+\)|\([a-z]{1,2}\)|\([ivxlcdm]+\))[ \t]+", re.IGNORECASE)


@dataclass(frozen=True)
class Boundary:
    offset: int
    provision_id: str
    heading: str | None


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _act_headings(document_id: str) -> dict[str, str]:
    xml_files = {
        "dpdp_act_2023": "corpus/structured_sources/the-digital-personal-data-protection-act-2023.xml",
        "it_act_2000": "corpus/structured_sources/the-information-technology-act-2000.xml",
    }
    path = PROJECT_ROOT / xml_files[document_id]
    root = ET.parse(path).getroot()
    headings = {}
    for element in root.iter():
        if _local_name(element.tag) != "section":
            continue
        children = {_local_name(child.tag): child for child in element}
        number = " ".join(children.get("num", ET.Element("num")).itertext()).strip()
        heading = " ".join(children.get("heading", ET.Element("heading")).itertext()).strip()
        if number:
            headings[number.upper()] = heading
    return headings


def _rule_ids(document_id: str) -> set[str]:
    last = 23 if document_id == "dpdp_rules_2025" else 19
    ids = {str(number) for number in range(1, last + 1)}
    if document_id == "it_intermediary_rules":
        ids.add("4A")
    return ids


def _page_spans(pages: list[Page]) -> tuple[str, list[tuple[int, int, int]]]:
    parts: list[str] = []
    spans: list[tuple[int, int, int]] = []
    offset = 0
    for page in pages:
        # The IT Act PDF begins with four arrangement/index pages. Keep them in
        # `pages` for provenance, but do not let their duplicate headings pollute search.
        if page.document_id == "it_act_2000" and page.page_number <= 4:
            continue
        if parts:
            parts.append("\n\f\n")
            offset += 3
        start = offset
        parts.append(page.text)
        offset += len(page.text)
        spans.append((start, offset, page.page_number))
    return "".join(parts), spans


def _boundaries(document_id: str, text: str) -> list[Boundary]:
    if document_id in {"dpdp_act_2023", "it_act_2000"}:
        headings = _act_headings(document_id)
        allowed = set(headings)
    else:
        headings = {}
        allowed = _rule_ids(document_id)
    found: list[Boundary] = []
    seen: set[str] = set()
    for match in MARKER.finditer(text):
        number = match.group("number").upper()
        if number not in allowed or number in seen:
            continue
        line_end = text.find("\n", match.end())
        line = text[match.end() : line_end if line_end >= 0 else len(text)].strip()
        if re.match(r"(?i)(?:ins\.|subs\.|omitted\b|w\.e\.f\.)", line):
            continue
        seen.add(number)
        if document_id in headings:
            heading = headings[number]
        else:
            heading = re.split(r"\s+[—–-]\s*", line, maxsplit=1)[0].strip()[:500] or None
        found.append(Boundary(match.start(), number, heading))
    return found


def _split_offsets(text: str, absolute_start: int, limit: int = MAX_CHARS) -> list[tuple[int, int]]:
    offsets = []
    start = 0
    while start < len(text):
        end = min(start + limit, len(text))
        if end < len(text):
            legal_cuts = [match.start() for match in LEGAL_SUBDIVISION.finditer(text, start + limit // 2, end)]
            if legal_cuts:
                end = legal_cuts[-1]
            else:
                line_break = text.rfind("\n", start + limit // 2, end)
                if line_break > start:
                    end = line_break + 1
                else:
                    space = text.rfind(" ", start + limit // 2, end)
                    if space > start:
                        end = space + 1
        offsets.append((absolute_start + start, absolute_start + end))
        start = end
    return offsets


def chunk_pages(document_id: str, pages: list[Page]) -> list[dict]:
    text, page_spans = _page_spans(pages)
    boundaries = _boundaries(document_id, text)
    if not boundaries:
        ranges = [span[:2] for span in page_spans]
        segments = [(start, end, None, None, "page_fallback") for start, end in ranges if text[start:end].strip()]
    else:
        segments = []
        first = boundaries[0].offset
        if text[:first].strip():
            segments.append((0, first, None, None, "page_fallback"))
        for index, boundary in enumerate(boundaries):
            end = boundaries[index + 1].offset if index + 1 < len(boundaries) else len(text)
            if text[boundary.offset:end].strip():
                segments.append((boundary.offset, end, boundary.provision_id, boundary.heading, "verified_marker"))

    chunks = []
    for segment_start, segment_end, provision_id, heading, method in segments:
        raw = text[segment_start:segment_end]
        for start, end in _split_offsets(raw, segment_start):
            passage = text[start:end]
            if not passage.strip():
                continue
            citations = [page_number for page_start, page_end, page_number in page_spans if start < page_end and end > page_start]
            if not citations:
                continue
            chunks.append(
                {
                    "document_id": document_id,
                    "chunk_index": len(chunks),
                    "provision_id": provision_id,
                    "provision_heading": heading,
                    "source_text": passage,
                    "page_start": min(citations),
                    "page_end": max(citations),
                    "page_numbers": citations,
                    "split_method": method if provision_id else "page_fallback",
                }
            )
    return chunks
