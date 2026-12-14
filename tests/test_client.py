"""Tests for the Streamlit HTTP client."""

from __future__ import annotations

import httpx
import pytest

from app.client import APIClientError, analyze, get_roles, health


def test_health_success() -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, json={"status": "ok"})
    )
    assert health("http://testserver", transport=transport) == {"status": "ok"}


def test_get_roles_success() -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            json={"roles": ["AI Engineer"], "levels": ["fresher", "experienced"]},
        )
    )
    result = get_roles("http://testserver", transport=transport)
    assert result["roles"] == ["AI Engineer"]


def test_analyze_4xx_message() -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            400,
            json={"detail": "unsupported file type"},
        )
    )
    with pytest.raises(APIClientError, match="unsupported file type"):
        analyze(
            "http://testserver",
            filename="resume.exe",
            file_bytes=b"bad",
            jd_text="Python",
            role="",
            level="fresher",
            transport=transport,
        )


def test_connection_error() -> None:
    def raise_connection_error(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline", request=request)

    transport = httpx.MockTransport(raise_connection_error)
    with pytest.raises(APIClientError, match="Backend not reachable"):
        health("http://testserver", transport=transport)
