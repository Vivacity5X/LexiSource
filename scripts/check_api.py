"""Exercise the FastAPI handlers against the local ingested database."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import HTTPException
from starlette.requests import Request

from app.db import init_db
from app.library import (
    PinCreate,
    PinUpdate,
    ThreadCreate,
    ThreadUpdate,
    create_thread,
    delete_thread,
    library_chunk,
    library_home,
    library_tree,
    pin_passage,
    print_thread,
    unpin_passage,
    update_pin,
    update_thread,
)
from app.main import (
    AskRequest,
    SearchRequest,
    ask_documents,
    health_check,
    list_documents,
    search_documents,
)


def main() -> None:
    init_db()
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

    tree = library_tree()
    if len(tree["documents"]) != 4 or not tree["documents"][0]["sections"]:
        raise SystemExit("Library section tree is missing indexed sources or sections")
    passage = library_chunk(results["results"][0]["chunk_id"])
    if not passage["citation"] or passage["chunk_id"] != results["results"][0]["chunk_id"]:
        raise SystemExit("Library passage did not return its verified citation")
    request_scope = {
        "type": "http", "method": "GET", "path": "/",
        "headers": [], "query_string": b"", "server": ("test", 80), "client": ("test", 1),
        "scheme": "http", "http_version": "1.1", "root_path": "",
    }
    home = library_home(Request(request_scope))
    if "library-tree" not in home.body.decode("utf-8") or "search-form" not in home.body.decode("utf-8"):
        raise SystemExit("Library browser page is missing its section tree or search form")
    thread = create_thread(ThreadCreate(title="API smoke check", question="Check a source", notes="Draft note"))
    thread_id = thread["id"]
    try:
        pinned = pin_passage(thread_id, PinCreate(chunk_id=passage["chunk_id"], note="Keep this source"))
        if len(pinned["pins"]) != 1 or not pinned["pins"][0]["citation"]:
            raise SystemExit("Research thread did not retain the pinned passage and citation")
        updated = update_thread(thread_id, ThreadUpdate(notes="Updated research note"))
        update_pin(thread_id, passage["chunk_id"], PinUpdate(note="Checked source wording"))
        print_scope = {
            "type": "http", "method": "GET", "path": f"/threads/{thread_id}/print",
            "headers": [], "query_string": b"", "server": ("test", 80), "client": ("test", 1),
            "scheme": "http", "http_version": "1.1", "root_path": "",
        }
        printable = print_thread(Request(print_scope), thread_id)
        if "Updated research note" not in printable.body.decode("utf-8") or not updated["title"]:
            raise SystemExit("Printable research note is missing thread content")
        unpin_passage(thread_id, passage["chunk_id"])
    finally:
        delete_thread(thread_id)
    print("API handlers validated: search, grounded answers, refusal, library tree, verified passages, thread editing, pinning, and printable notes.")


if __name__ == "__main__":
    main()
