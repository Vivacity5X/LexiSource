"""Login token, authentication, and request validation checks."""

import asyncio

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from starlette.requests import Request
from starlette.responses import Response

from app.auth import (
    COOKIE_NAME,
    SESSION_TTL_SECONDS,
    LoginMiddleware,
    LoginRequest,
    issue_session,
    login,
    verify_session,
)
from app.library import ThreadCreate
from app.main import SearchRequest


def configure_auth(monkeypatch):
    monkeypatch.setenv("LEXISOURCE_USERNAME", "researcher")
    monkeypatch.setenv("LEXISOURCE_PASSWORD", "a-long-test-password")
    monkeypatch.setenv("LEXISOURCE_SESSION_SECRET", "test-session-secret-that-is-at-least-32-chars")


def test_login_sets_http_only_signed_session(monkeypatch):
    configure_auth(monkeypatch)
    response = Response()

    login(LoginRequest(username="researcher", password="a-long-test-password"), response)

    cookie = response.headers["set-cookie"]
    token = cookie.split(";", 1)[0].split("=", 1)[1]
    assert "httponly" in cookie.lower()
    assert verify_session(token)


def test_login_rejects_wrong_credentials(monkeypatch):
    configure_auth(monkeypatch)

    with pytest.raises(HTTPException) as error:
        login(LoginRequest(username="researcher", password="a-different-password"), Response())

    assert error.value.status_code == 401


def test_session_expires_and_rejects_tampering(monkeypatch):
    configure_auth(monkeypatch)
    token = issue_session("researcher", now=1_000)

    assert verify_session(token, now=1_001)
    assert not verify_session(token + "tampered", now=1_001)
    assert not verify_session(token, now=1_000 + SESSION_TTL_SECONDS)


def test_login_middleware_redirects_anonymous_browser_and_accepts_session(monkeypatch):
    configure_auth(monkeypatch)
    middleware = LoginMiddleware(lambda scope, receive, send: None)

    async def call(scope):
        request = Request(scope)

        async def next_response(_request):
            return Response("private page", status_code=200)

        return await middleware.dispatch(request, next_response)

    base_scope = {
        "type": "http", "method": "GET", "path": "/", "raw_path": b"/", "query_string": b"",
        "headers": [], "server": ("test", 80), "client": ("test", 1), "scheme": "http", "http_version": "1.1",
    }
    anonymous_response = asyncio.run(call(base_scope))
    assert anonymous_response.status_code == 303
    assert anonymous_response.headers["location"] == "/login"

    token = issue_session("researcher")
    authenticated_scope = {**base_scope, "headers": [(b"cookie", f"{COOKIE_NAME}={token}".encode())]}
    authenticated_response = asyncio.run(call(authenticated_scope))
    assert authenticated_response.status_code == 200


@pytest.mark.parametrize(
    "payload",
    [
        {"query": "ab"},
        {"query": "   "},
        {"query": "A valid question", "top_k": 0},
        {"query": "A valid question", "top_k": 21},
    ],
)
def test_search_request_rejects_invalid_query_and_top_k(payload):
    with pytest.raises(ValidationError):
        SearchRequest.model_validate(payload)


@pytest.mark.parametrize(
    "payload",
    [
        {"username": "", "password": "some-password"},
        {"username": "   ", "password": "some-password"},
        {"username": "researcher", "password": "short"},
        {"username": "researcher", "password": "x" * 257},
    ],
)
def test_login_request_rejects_invalid_credentials(payload):
    with pytest.raises(ValidationError):
        LoginRequest.model_validate(payload)


def test_thread_input_limits_are_enforced():
    with pytest.raises(ValidationError):
        ThreadCreate(title="", notes="")
    with pytest.raises(ValidationError):
        ThreadCreate(title="   ", notes="")
    with pytest.raises(ValidationError):
        ThreadCreate(title="Research", notes="x" * 20_001)
