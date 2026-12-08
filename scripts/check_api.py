"""Exercise the FastAPI handlers against the local ingested database."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import HTTPException

from app.main import (
    AskRequest,
    SearchRequest,
    ask_documents,
    health_check,
    list_documents,
    search_documents,
)


def main() -> None:
    health = health_check()
    documents = list_documents()
    if health["status"] != "healthy" or len(documents) != 4:
        raise SystemExit("Health/document-list check failed")
    request = SearchRequest(
        query="What should a Data Fiduciary tell affected people and the Board after learning of a personal data breach?",
        top_k=3,
    )
    results = search_documents(request)
    if results["count"] != 3 or not all("pdf_pages" in hit and "text" in hit for hit in results["results"]):
        raise SystemExit("Search response is missing ranked source text or citation pages")
    filtered = search_documents(SearchRequest(query="electronic records writing", top_k=3, document_id="it_act_2000"))
    if not filtered["results"] or any(hit["document_id"] != "it_act_2000" for hit in filtered["results"]):
        raise SystemExit("Document filter check failed")
    try:
        search_documents(SearchRequest(query="test query", document_id="unknown"))
    except HTTPException as error:
        if error.status_code != 404:
            raise
    else:
        raise SystemExit("Unknown document ID should return HTTP 404")

    supported = ask_documents(AskRequest(query=request.query, top_k=3))
    if not supported["supported"] or not supported["citations"]:
        raise SystemExit("Supported /ask query did not return verified citations")
    refused = ask_documents(
        AskRequest(query="What lawful bases for processing personal data does the EU GDPR recognize?", top_k=3)
    )
    if refused["supported"] or not refused["closest_sections"] or not refused["citations"]:
        raise SystemExit("Unsupported /ask query did not refuse with closest cited sections")
    if "minimum_semantic_similarity" in AskRequest.model_fields:
        raise SystemExit("Clients must not be able to override the support threshold")
    print("API handlers validated: health, documents, cited search, filtering, unsupported IDs, grounded answers, and refusal.")


if __name__ == "__main__":
    main()
