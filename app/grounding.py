"""Extractive grounded responses with explicit refusal and closest sources."""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from app.citations import verify_and_format
from app.config import DEFAULT_MIN_SEMANTIC_SIMILARITY
from app.retrieval import search, tokenize

STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "before", "by", "can", "does", "for", "from",
    "how", "in", "is", "it", "must", "of", "on", "or", "the", "to", "under", "what", "when", "which",
    "who", "with", "would",
}
SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")


def _excerpt(source_text: str, query: str, max_chars: int = 850) -> str:
    query_terms = set(tokenize(query)) - STOP_WORDS
    sentences = [part.strip() for part in SENTENCE.split(source_text) if part.strip()]
    if not sentences:
        return ""
    ranked = sorted(
        enumerate(sentences),
        key=lambda item: (-len(query_terms.intersection(tokenize(item[1]))), item[0]),
    )
    selected: list[str] = []
    size = 0
    for _, sentence in ranked:
        extra = len(sentence) + (1 if selected else 0)
        if size + extra > max_chars:
            continue
        selected.append(sentence)
        size += extra
        if len(selected) == 2:
            break
    if not selected:
        return sentences[0]
    return " ".join(selected)


def grounded_response(
    session: Session,
    query: str,
    top_k: int = 3,
    document_id: str | None = None,
    minimum_semantic_similarity: float = DEFAULT_MIN_SEMANTIC_SIMILARITY,
) -> dict:
    hits = search(session, query, top_k=max(3, top_k), document_id=document_id)
    verified_hits = []
    for hit in hits:
        hit["citation"] = verify_and_format(session, hit)
        hit["excerpt"] = _excerpt(hit["text"], query)
        verified_hits.append(hit)

    supported_hits = [hit for hit in verified_hits if hit["semantic_score"] >= minimum_semantic_similarity]
    if not supported_hits:
        closest = verified_hits[: max(1, top_k)]
        return {
            "supported": False,
            "answer": "I could not verify an answer in the supplied documents. These are the closest indexed sections to review:",
            "citations": [hit["citation"] for hit in closest],
            "closest_sections": closest,
            "support_threshold": minimum_semantic_similarity,
        }

    selected = supported_hits[: max(1, min(top_k, 3))]
    answer_lines = [f'“{hit["excerpt"]}” {hit["citation"]}' for hit in selected if hit["excerpt"]]
    return {
        "supported": True,
        "answer": "Relevant wording from the supplied sources:\n\n" + "\n\n".join(answer_lines),
        "citations": [hit["citation"] for hit in selected],
        "closest_sections": [],
        "support_threshold": minimum_semantic_similarity,
    }
