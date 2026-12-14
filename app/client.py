"""HTTP client for the Resume Matcher FastAPI backend."""

from __future__ import annotations

from typing import Any

import httpx


class APIClientError(RuntimeError):
    """A backend error that can be shown directly in Streamlit."""


def _base_url(api_url: str) -> str:
    """Normalize an API base URL."""
    return api_url.strip().rstrip("/")


def _request(
    method: str,
    api_url: str,
    path: str,
    *,
    transport: httpx.BaseTransport | None = None,
    **kwargs: Any,
) -> httpx.Response:
    """Send one HTTP request with consistent error handling."""
    with httpx.Client(
        base_url=_base_url(api_url),
        transport=transport,
        timeout=30.0,
    ) as client:
        try:
            return client.request(method, path, **kwargs)
        except httpx.RequestError as exc:
            raise APIClientError("Backend not reachable") from exc


def health(api_url: str, transport: httpx.BaseTransport | None = None) -> dict[str, Any]:
    """Call GET /health."""
    response = _request("GET", api_url, "/health", transport=transport)
    if response.status_code >= 400:
        raise APIClientError(_response_message(response))
    return response.json()


def get_roles(api_url: str, transport: httpx.BaseTransport | None = None) -> dict[str, Any]:
    """Call GET /roles."""
    response = _request("GET", api_url, "/roles", transport=transport)
    if response.status_code >= 400:
        raise APIClientError(_response_message(response))
    return response.json()


def analyze(
    api_url: str,
    *,
    filename: str,
    file_bytes: bytes,
    jd_text: str,
    role: str,
    level: str,
    mime_type: str = "application/octet-stream",
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    """Call POST /analyze with an in-memory resume upload."""
    response = _request(
        "POST",
        api_url,
        "/analyze",
        transport=transport,
        data={
            "jd_text": jd_text,
            "role": role,
            "level": level,
        },
        files={
            "resume": (filename, file_bytes, mime_type),
        },
    )
    if response.status_code >= 400:
        raise APIClientError(_response_message(response))
    return response.json()


def _response_message(response: httpx.Response) -> str:
    """Convert a FastAPI 4xx body into a concise message."""
    try:
        payload = response.json()
    except ValueError:
        return f"Request failed ({response.status_code})"
    detail = payload.get("detail") if isinstance(payload, dict) else None
    if isinstance(detail, str):
        return detail
    if detail is not None:
        return str(detail)
    return f"Request failed ({response.status_code})"
