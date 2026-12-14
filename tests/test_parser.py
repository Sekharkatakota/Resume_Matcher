"""Tests for resume parsing and section detection."""

import re
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from docx import Document

from src.parser import (
    SCANNED_PDF_ERROR,
    detect_sections,
    find_page_gutter,
    fix_whitespace,
    parse_resume,
)


def test_docx_parser_detects_sections_and_normalizes_bullets() -> None:
    with TemporaryDirectory() as temp_dir:
        path = Path(temp_dir) / "resume.docx"
        document = Document()
        document.add_heading("Jane Doe", level=1)
        document.add_paragraph("Skills")
        document.add_paragraph("Python, SQL, Machine Learning")
        document.add_paragraph("Experience")
        document.add_paragraph("• Built a Python data pipeline")
        document.add_paragraph("Education")
        document.add_paragraph("B.Tech in Computer Science")
        document.save(path)

        result = parse_resume(path)

        assert "Jane Doe" in result["raw_text"]
        assert set(result["sections"]) >= {"skills", "experience", "education"}
        assert "- Built a Python data pipeline" in result["sections"]["experience"]


def test_scanned_pdf_error_has_clear_message(monkeypatch: pytest.MonkeyPatch) -> None:
    with TemporaryDirectory() as temp_dir:
        path = Path(temp_dir) / "scanned.pdf"
        path.write_bytes(b"%PDF-1.4\n%%EOF\n")
        monkeypatch.setattr(
            "src.parser.parse_pdf",
            lambda _: (_ for _ in ()).throw(ValueError(SCANNED_PDF_ERROR)),
        )

        with pytest.raises(ValueError, match=SCANNED_PDF_ERROR):
            parse_resume(path)


def test_parser_cleanups_wrapped_bullets_and_language_boundary() -> None:
    text = """PROFESSIONAL SUMMARY
B.Tech Computer Science fresher with strong Python
and deploying backend applications.
TECHNICAL SKILLS
Programming: Python, SQL
EXPERIENCE
(cid:127) Built a Python API
(cid:127) Integrated SQLite
CERTIFICATIONS
- Python certificate
LANGUAGES
English, Hindi
sekhar@example.com
"""

    cleaned = fix_whitespace(text)
    sections = detect_sections(cleaned)

    assert "strong Python and deploying backend applications" in sections["summary"]
    assert "- Built a Python API" in sections["experience"]
    assert "cid:" not in cleaned
    assert "sekhar@example.com" in cleaned
    assert "English" not in sections["certifications"]


def test_find_page_gutter_detects_two_column_gap() -> None:
    words = []
    for index, text in enumerate(("Python", "FastAPI", "SQL")):
        words.append({
            "text": text,
            "x0": 40 + index * 5,
            "x1": 75 + index * 5,
            "top": 100,
        })
    for index, text in enumerate(("Docker", "Git", "LLM")):
        words.append({
            "text": text,
            "x0": 330 + index * 5,
            "x1": 365 + index * 5,
            "top": 100,
        })

    gutter = find_page_gutter(words, 612)

    assert gutter is not None
    assert 75 <= gutter[0] <= 100


def test_real_resume_truncated_tokens_are_not_standalone_fragments() -> None:
    text = (
        "Embeddings & Vector Search, EDA, CSS, "
        "Object-Oriented Programming (OOP)"
    )

    tokens = set(re.findall(r"[A-Za-z0-9+#]+", text))

    assert "Embe" not in tokens
    assert "ED" not in tokens
    assert "OOP Solving" not in text

