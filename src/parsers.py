"""Upload-safe resume parsing helpers."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import BinaryIO

from .parser import parse_docx, parse_pdf, parse_resume, detect_sections, fix_whitespace


MAX_UPLOAD_BYTES = 5 * 1024 * 1024
SUPPORTED_TYPES = {".pdf", ".docx", ".txt"}


def parse_uploaded_resume(
    filename: str,
    file_obj: BinaryIO,
) -> dict[str, object]:
    """Validate and parse an uploaded PDF, DOCX, or TXT resume."""
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_TYPES:
        raise ValueError("unsupported file type; upload a PDF, DOCX, or TXT file")

    content = file_obj.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError("resume file exceeds the 5 MB size limit")
    if not content:
        raise ValueError("resume file is empty")

    if suffix == ".txt":
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("TXT resume must use UTF-8 encoding") from exc
        text = fix_whitespace(text)
        if not text:
            raise ValueError("resume contains no extractable text")
        return {"raw_text": text, "sections": detect_sections(text)}

    suffix_name = ".pdf" if suffix == ".pdf" else ".docx"
    with tempfile.NamedTemporaryFile(suffix=suffix_name, delete=True) as temp:
        temp.write(content)
        temp.flush()
        return parse_resume(Path(temp.name))
