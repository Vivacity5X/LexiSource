"""Library browser and persistent research thread endpoints."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.templating import Jinja2Templates

from app.citations import verify_and_format
from app.db import SessionLocal
from app.models import Chunk, Document, ResearchThread, ThreadPin

APP_DIR = Path(__file__).resolve().parent
router = APIRouter()
templates = Jinja2Templates(directory=str(APP_DIR / "templates"))


class ThreadCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    question: str = Field(default="", max_length=4000)
    notes: str = Field(default="", max_length=20000)

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("title cannot be blank")
        return normalized


class ThreadUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    question: str | None = Field(default=None, max_length=4000)
    notes: str | None = Field(default=None, max_length=20000)

    @field_validator("title")
    @classmethod
    def optional_title_must_not_be_blank(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("title cannot be blank")
        return normalized


class PinCreate(BaseModel):
    chunk_id: int = Field(gt=0)
    note: str = Field(default="", max_length=4000)


class PinUpdate(BaseModel):
    note: str = Field(max_length=4000)


def _get_thread(session: Session, thread_id: int) -> ResearchThread:
    thread = session.get(ResearchThread, thread_id)
    if thread is None:
        raise HTTPException(status_code=404, detail="Research thread not found")
    return thread


def _section_order(section: dict) -> tuple[bool, int, str]:
    provision_id = section["provision_id"]
    if provision_id is None:
        return (True, 0, "")
    match = re.match(r"(\d+)(.*)", provision_id)
    if match:
        return (False, int(match.group(1)), match.group(2).casefold())
    return (False, 0, provision_id.casefold())


def _thread_payload(session: Session, thread: ResearchThread) -> dict:
    pins = session.scalars(
        select(ThreadPin).where(ThreadPin.thread_id == thread.id).order_by(ThreadPin.id)
    ).all()
    passages = []
    for pin in pins:
        chunk = session.get(Chunk, pin.chunk_id)
        if chunk is None:
            continue
        passages.append(
            {
                "chunk_id": chunk.id,
                "document_id": chunk.document_id,
                "filename": session.get(Document, chunk.document_id).filename,
                "provision_id": chunk.provision_id,
                "provision_heading": chunk.provision_heading,
                "pdf_pages": chunk.page_numbers,
                "text": chunk.source_text,
                "citation": verify_and_format(
                    session,
                    {"chunk_id": chunk.id, "document_id": chunk.document_id, "pdf_pages": chunk.page_numbers},
                ),
                "note": pin.note,
            }
        )
    return {
        "id": thread.id,
        "title": thread.title,
        "question": thread.question,
        "notes": thread.notes,
        "created_at": thread.created_at,
        "updated_at": thread.updated_at,
        "pins": passages,
    }


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
def library_home(request: Request):
    return templates.TemplateResponse(request=request, name="library.html", context={})


@router.get("/api/library/tree")
def library_tree():
    with SessionLocal() as session:
        documents = session.scalars(select(Document).order_by(Document.title)).all()
        chunks = session.scalars(select(Chunk).order_by(Chunk.document_id, Chunk.chunk_index)).all()
        by_document: dict[str, list[Chunk]] = {}
        for chunk in chunks:
            by_document.setdefault(chunk.document_id, []).append(chunk)
        result = []
        for document in documents:
            grouped: dict[str, dict] = {}
            for chunk in by_document.get(document.id, []):
                key = chunk.provision_id or "__other__"
                section = grouped.setdefault(
                    key,
                    {
                        "provision_id": chunk.provision_id,
                        "heading": chunk.provision_heading or (f"Section {chunk.provision_id}" if document.document_type == "act" else f"Rule {chunk.provision_id}") if chunk.provision_id else "Other passages",
                        "chunks": [],
                    },
                )
                section["chunks"].append(
                    {
                        "chunk_id": chunk.id,
                        "pages": chunk.page_numbers,
                        "preview": chunk.source_text[:240],
                    }
                )
            sections = sorted(
                grouped.values(),
                key=_section_order,
            )
            result.append(
                {
                    "document_id": document.id,
                    "title": document.title,
                    "filename": document.filename,
                    "document_type": document.document_type,
                    "source_version": document.source_version,
                    "pdf_page_count": document.pdf_page_count,
                    "sections": sections,
                }
            )
        return {"documents": result}


@router.get("/api/library/chunks/{chunk_id}")
def library_chunk(chunk_id: int):
    with SessionLocal() as session:
        chunk = session.get(Chunk, chunk_id)
        if chunk is None:
            raise HTTPException(status_code=404, detail="Library passage not found")
        document = session.get(Document, chunk.document_id)
        citation = verify_and_format(
            session,
            {"chunk_id": chunk.id, "document_id": chunk.document_id, "pdf_pages": chunk.page_numbers},
        )
        return {
            "chunk_id": chunk.id,
            "document_id": chunk.document_id,
            "title": document.title,
            "filename": document.filename,
            "provision_id": chunk.provision_id,
            "provision_heading": chunk.provision_heading,
            "pdf_pages": chunk.page_numbers,
            "text": chunk.source_text,
            "citation": citation,
        }


@router.get("/api/threads")
def list_threads():
    with SessionLocal() as session:
        threads = session.scalars(select(ResearchThread).order_by(ResearchThread.updated_at.desc())).all()
        return {"threads": [_thread_payload(session, thread) for thread in threads]}


@router.post("/api/threads", status_code=201)
def create_thread(request: ThreadCreate):
    with SessionLocal() as session:
        thread = ResearchThread(title=request.title, question=request.question.strip(), notes=request.notes)
        session.add(thread)
        session.commit()
        session.refresh(thread)
        return _thread_payload(session, thread)


@router.get("/api/threads/{thread_id}")
def get_thread(thread_id: int):
    with SessionLocal() as session:
        return _thread_payload(session, _get_thread(session, thread_id))


@router.patch("/api/threads/{thread_id}")
def update_thread(thread_id: int, request: ThreadUpdate):
    with SessionLocal() as session:
        thread = _get_thread(session, thread_id)
        for field in ("title", "question", "notes"):
            value = getattr(request, field)
            if value is not None:
                setattr(thread, field, value)
        session.commit()
        session.refresh(thread)
        return _thread_payload(session, thread)


@router.delete("/api/threads/{thread_id}", status_code=204)
def delete_thread(thread_id: int):
    with SessionLocal() as session:
        thread = _get_thread(session, thread_id)
        session.query(ThreadPin).filter(ThreadPin.thread_id == thread_id).delete()
        session.delete(thread)
        session.commit()


@router.post("/api/threads/{thread_id}/pins", status_code=201)
def pin_passage(thread_id: int, request: PinCreate):
    with SessionLocal() as session:
        _get_thread(session, thread_id)
        chunk = session.get(Chunk, request.chunk_id)
        if chunk is None:
            raise HTTPException(status_code=404, detail="Passage does not exist in the library")
        verify_and_format(
            session,
            {"chunk_id": chunk.id, "document_id": chunk.document_id, "pdf_pages": chunk.page_numbers},
        )
        pin = ThreadPin(thread_id=thread_id, chunk_id=chunk.id, note=request.note)
        session.add(pin)
        thread = session.get(ResearchThread, thread_id)
        thread.updated_at = datetime.now(UTC)
        try:
            session.commit()
        except IntegrityError as error:
            session.rollback()
            raise HTTPException(status_code=409, detail="Passage is already pinned to this thread") from error
        return _thread_payload(session, _get_thread(session, thread_id))


@router.patch("/api/threads/{thread_id}/pins/{chunk_id}")
def update_pin(thread_id: int, chunk_id: int, request: PinUpdate):
    with SessionLocal() as session:
        _get_thread(session, thread_id)
        pin = session.scalar(
            select(ThreadPin).where(ThreadPin.thread_id == thread_id, ThreadPin.chunk_id == chunk_id)
        )
        if pin is None:
            raise HTTPException(status_code=404, detail="Pinned passage not found")
        pin.note = request.note
        thread = session.get(ResearchThread, thread_id)
        thread.updated_at = datetime.now(UTC)
        session.commit()
        return _thread_payload(session, _get_thread(session, thread_id))


@router.delete("/api/threads/{thread_id}/pins/{chunk_id}", status_code=204)
def unpin_passage(thread_id: int, chunk_id: int):
    with SessionLocal() as session:
        _get_thread(session, thread_id)
        pin = session.scalar(
            select(ThreadPin).where(ThreadPin.thread_id == thread_id, ThreadPin.chunk_id == chunk_id)
        )
        if pin is None:
            raise HTTPException(status_code=404, detail="Pinned passage not found")
        session.delete(pin)
        thread = session.get(ResearchThread, thread_id)
        thread.updated_at = datetime.now(UTC)
        session.commit()


@router.get("/threads/{thread_id}/print", response_class=HTMLResponse, include_in_schema=False)
def print_thread(request: Request, thread_id: int):
    with SessionLocal() as session:
        thread = _get_thread(session, thread_id)
        return templates.TemplateResponse(
            request=request,
            name="print_note.html",
            context={"thread": _thread_payload(session, thread)},
        )


def mount_library(app: FastAPI) -> None:
    app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")
    app.include_router(router)
