"""Evaluation dashboard for citation quality and refusal behavior."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from starlette.templating import Jinja2Templates

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPORT_PATH = PROJECT_ROOT / "docs" / "day2-evaluation-report.json"
router = APIRouter()
templates = Jinja2Templates(directory=str(PROJECT_ROOT / "app" / "templates"))


def _load_report() -> dict:
    if not REPORT_PATH.exists():
        raise HTTPException(
            status_code=503,
            detail="Evaluation data is missing. Run `uv run python scripts\\evaluate_retrieval.py`.",
        )
    try:
        return json.loads(REPORT_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=503, detail="Evaluation data could not be read.") from error


@router.get("/evaluation", response_class=HTMLResponse, include_in_schema=False)
def evaluation_page(request: Request):
    return templates.TemplateResponse(request=request, name="evaluation.html", context={})


@router.get("/api/evaluation/report")
def evaluation_report():
    return _load_report()


def mount_evaluation(app: FastAPI) -> None:
    app.include_router(router)
