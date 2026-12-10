"""Local single-user login with signed, expiring HTTP-only cookies."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import time
from pathlib import Path

from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, Field, field_validator
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.templating import Jinja2Templates

PROJECT_ROOT = Path(__file__).resolve().parents[1]
COOKIE_NAME = "lexisource_session"
SESSION_TTL_SECONDS = 8 * 60 * 60
router = APIRouter()
templates = Jinja2Templates(directory=str(PROJECT_ROOT / "app" / "templates"))


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=8, max_length=256)

    @field_validator("username")
    @classmethod
    def username_must_not_be_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("username cannot be blank")
        return normalized


def auth_values() -> tuple[str, str, str]:
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    username = os.getenv("LEXISOURCE_USERNAME", "")
    password = os.getenv("LEXISOURCE_PASSWORD", "")
    secret = os.getenv("LEXISOURCE_SESSION_SECRET", "")
    if (
        not re.fullmatch(r"[A-Za-z0-9_.@-]{1,80}", username)
        or len(password) < 12
        or len(secret) < 32
    ):
        raise RuntimeError(
            "Local login is missing or too weak. Run .\\install.ps1 or uv run python scripts\\setup_local_auth.py."
        )
    return username, password, secret


def validate_auth_config() -> None:
    auth_values()


def issue_session(username: str, now: int | None = None) -> str:
    configured_user, _, secret = auth_values()
    if not hmac.compare_digest(username.encode("utf-8"), configured_user.encode("utf-8")):
        raise ValueError("Cannot issue a session for an unknown user")
    payload = json.dumps(
        {"sub": username, "exp": (now if now is not None else int(time.time())) + SESSION_TTL_SECONDS},
        separators=(",", ":"),
    ).encode("utf-8")
    encoded = base64.urlsafe_b64encode(payload).rstrip(b"=")
    signature = hmac.new(secret.encode("utf-8"), encoded, hashlib.sha256).hexdigest().encode("ascii")
    return f"{encoded.decode('ascii')}.{signature.decode('ascii')}"


def verify_session(token: str | None, now: int | None = None) -> bool:
    if not token or "." not in token:
        return False
    try:
        username, _, secret = auth_values()
        encoded_text, signature_text = token.rsplit(".", 1)
        encoded = encoded_text.encode("ascii")
        expected = hmac.new(secret.encode("utf-8"), encoded, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature_text, expected):
            return False
        payload_bytes = base64.urlsafe_b64decode(encoded + b"=" * (-len(encoded) % 4))
        payload = json.loads(payload_bytes.decode("utf-8"))
        current_time = now if now is not None else int(time.time())
        return payload.get("sub") == username and isinstance(payload.get("exp"), int) and payload["exp"] > current_time
    except (RuntimeError, ValueError, TypeError, UnicodeDecodeError, json.JSONDecodeError):
        return False


class LoginMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        public_paths = {"/health", "/login", "/api/login", "/docs", "/redoc", "/openapi.json"}
        if path in public_paths or path.startswith(("/static/", "/docs/")):
            return await call_next(request)
        if verify_session(request.cookies.get(COOKIE_NAME)):
            return await call_next(request)
        is_api = path.startswith("/api/") or path in {"/documents", "/search", "/ask"}
        if is_api or request.method not in {"GET", "HEAD"}:
            return JSONResponse({"detail": "Login required"}, status_code=401)
        return RedirectResponse(url="/login", status_code=303)


@router.get("/login", response_class=HTMLResponse, include_in_schema=False)
def login_page(request: Request):
    if verify_session(request.cookies.get(COOKIE_NAME)):
        return RedirectResponse(url="/", status_code=303)
    return templates.TemplateResponse(request=request, name="login.html", context={})


@router.post("/api/login", status_code=204)
def login(request: LoginRequest, response: Response):
    username, password, _ = auth_values()
    submitted_user = request.username.strip()
    valid_user = hmac.compare_digest(submitted_user.encode("utf-8"), username.encode("utf-8"))
    valid_password = hmac.compare_digest(request.password.encode("utf-8"), password.encode("utf-8"))
    if not (valid_user and valid_password):
        raise HTTPException(status_code=401, detail="Username or password is incorrect")
    response.set_cookie(
        key=COOKIE_NAME,
        value=issue_session(username),
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=os.getenv("LEXISOURCE_COOKIE_SECURE", "false").casefold() == "true",
        samesite="strict",
        path="/",
    )
    response.status_code = 204
    return response


@router.post("/api/logout", status_code=204)
def logout(response: Response):
    response.delete_cookie(key=COOKIE_NAME, path="/", httponly=True, samesite="strict")
    response.status_code = 204
    return response


def mount_auth(app) -> None:
    app.add_middleware(LoginMiddleware)
    app.include_router(router)
