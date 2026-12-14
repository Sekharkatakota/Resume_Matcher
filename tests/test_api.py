"""Tests for the FastAPI Resume Matcher backend."""

from io import BytesIO

from fastapi.testclient import TestClient

from api.main import app
from src.parsers import parse_uploaded_resume


client = TestClient(app)


def test_health_and_roles() -> None:
    health = client.get("/health")
    roles = client.get("/roles")

    assert health.status_code == 200
    assert health.json() == {"status": "ok"}
    assert roles.status_code == 200
    assert roles.json()["levels"] == ["fresher", "experienced"]
    assert "AI Engineer" in roles.json()["roles"]


def test_txt_upload_and_analyze() -> None:
    resume = (
        "Jane Doe\n"
        "SKILLS\nPython, SQL, Git\n"
        "EXPERIENCE\nBuilt Python applications and SQL reports.\n"
        "EDUCATION\nB.Tech in Computer Science\n"
    )
    jd = "Required: Python and SQL. Nice to have: Docker."

    response = client.post(
        "/analyze",
        data={"jd_text": jd, "level": "fresher"},
        files={"resume": ("resume.txt", resume.encode("utf-8"), "text/plain")},
    )

    assert response.status_code == 200
    payload = response.json()
    assert 0 <= payload["ats_score"] <= 100
    assert "matched" in payload
    assert "missing_required" in payload
    assert "per_gap_suggestions" in payload
    assert payload["resume_key_points"]["education_level"]


def test_upload_rejects_large_file_and_unknown_type() -> None:
    too_large = BytesIO(b"x" * (5 * 1024 * 1024 + 1))
    try:
        parse_uploaded_resume("resume.pdf", too_large)
    except ValueError as exc:
        assert "5 MB" in str(exc)
    else:
        raise AssertionError("large file was accepted")

    try:
        parse_uploaded_resume("resume.exe", BytesIO(b"test"))
    except ValueError as exc:
        assert "unsupported file type" in str(exc)
    else:
        raise AssertionError("unsupported file was accepted")
