"""Resume file parsing for PDF and DOCX documents."""

from __future__ import annotations

import re
from pathlib import Path
import pdfplumber
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph


SECTION_ALIASES = {
    "summary": (
        "summary",
        "professional summary",
        "profile",
        "career objective",
        "objective",
    ),
    "skills": (
        "skills",
        "technical skills",
        "core skills",
        "key skills",
        "competencies",
        "technologies",
    ),
    "experience": (
        "experience",
        "work experience",
        "professional experience",
        "employment",
        "employment history",
        "work history",
    ),
    "education": (
        "education",
        "academic background",
        "academics",
        "educational qualifications",
        "qualifications",
    ),
    "projects": (
        "projects",
        "project experience",
        "academic projects",
        "personal projects",
    ),
    "certifications": (
        "certifications",
        "certification",
        "licenses",
        "licenses and certifications",
        "professional certifications",
        "training",
    ),
}

BULLET_MARKS = ("•", "●", "▪", "◆", "·", "*", "-", "–", "—")
SCANNED_PDF_ERROR = "scanned PDF, OCR not supported"


def fix_whitespace(text: str) -> str:
    """Normalize whitespace and bullets while preserving line structure."""
    text = text.replace("\u00a0", " ").replace("\u200b", "")
    text = text.replace("(cid:127)", "-").replace("\uf0b7", "-")
    text = re.sub(r"\(cid:\s*\d+\)", "-", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            lines.append("")
            continue
        if line.startswith(BULLET_MARKS):
            line = re.sub(r"^[•●▪◆·*–—]\s*", "", line)
            line = re.sub(r"^-\s+", "", line)
            line = "- " + line
        lines.append(line)
    return reflow_lines(lines).strip()


def reflow_lines(lines: list[str]) -> str:
    """Join PDF line wraps without joining headings or bullet paragraphs."""
    result: list[str] = []
    for line in lines:
        if not line:
            if result and result[-1] != "":
                result.append("")
            continue

        if not result or result[-1] == "":
            result.append(line)
            continue

        previous = result[-1]
        is_heading = _looks_like_heading(line) or _looks_like_heading(previous)
        is_bullet = line.startswith("- ") or previous.startswith("- ")
        previous_ends_sentence = previous.endswith((".", ":", ";", "!", "?"))
        line_starts_lower = bool(re.match(r"[a-z]", line))

        if not is_heading and not is_bullet and not previous_ends_sentence:
            if line_starts_lower or len(line.split()) <= 3:
                result[-1] = f"{previous} {line}"
            else:
                result.append(line)
        else:
            result.append(line)
    return "\n".join(result)


def _looks_like_heading(line: str) -> bool:
    """Conservative heading detector for PDF text reflow."""
    clean = _normalize_header(line)
    if not clean or len(clean) > 60:
        return False
    if clean in set().union(*[
        set(aliases) for aliases in SECTION_ALIASES.values()
    ]):
        return True
    return (
        line.isupper()
        and len(line.split()) <= 8
        and not line.startswith("- ")
    )


def _block_text(element: object) -> str:
    """Extract text from a Word document block."""
    if isinstance(element, Paragraph):
        return element.text.strip()
    if isinstance(element, Table):
        rows = []
        for row in element.rows:
            cells = [fix_whitespace(cell.text) for cell in row.cells]
            rows.append(" | ".join(cell for cell in cells if cell))
        return "\n".join(rows)
    return ""


def _docx_body_text(document: Document) -> str:
    """Preserve Word body block order, including table content."""
    blocks: list[str] = []
    body = document.element.body
    for child in body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            blocks.append(_block_text(Paragraph(child, document)))
        elif tag == "tbl":
            blocks.append(_block_text(Table(child, document)))
    return "\n".join(block for block in blocks if block)


def _header_footer_lines(document: Document) -> set[str]:
    """Collect repeated or all Word header/footer text for removal."""
    ignored: set[str] = set()
    for section in document.sections:
        for container in (
            section.header,
            section.footer,
            section.first_page_header,
            section.first_page_footer,
        ):
            for paragraph in container.paragraphs:
                line = fix_whitespace(paragraph.text).lower()
                if line:
                    ignored.add(line)
    return ignored


def parse_docx(path: Path) -> str:
    """Extract clean text from a DOCX resume."""
    document = Document(str(path))
    ignored = _header_footer_lines(document)
    body = _docx_body_text(document)
    lines = []
    for line in body.splitlines():
        normalized = fix_whitespace(line).lower()
        if normalized and normalized not in ignored:
            lines.append(fix_whitespace(line))
    return fix_whitespace("\n".join(lines))


def _pdf_column_text(page: object) -> str:
    """Extract a PDF page using whole-word gutter and column reconstruction."""
    width = float(page.width)
    words = page.extract_words(
        x_tolerance=1.5,
        y_tolerance=3,
        use_text_flow=False,
        keep_blank_chars=False,
    )
    if not words:
        return ""

    gutter = find_page_gutter(words, width)
    if gutter is None:
        return _words_to_text(words)

    gutter_x, gutter_width = gutter
    left_words: list[dict[str, object]] = []
    right_words: list[dict[str, object]] = []
    full_width_words: list[dict[str, object]] = []

    for word in words:
        x0 = float(word["x0"])
        x1 = float(word["x1"])
        center = (x0 + x1) / 2
        spans_gutter = x0 < gutter_x and x1 > gutter_x + gutter_width
        if spans_gutter:
            full_width_words.append(word)
        elif center < gutter_x:
            left_words.append(word)
        else:
            right_words.append(word)

    left_text = _words_to_text(left_words)
    right_text = _words_to_text(right_words)
    full_text = _words_to_text(full_width_words)
    if full_text:
        return "\n".join(part for part in (full_text, left_text, right_text) if part)
    return "\n".join(part for part in (left_text, right_text) if part)


def find_page_gutter(
    words: list[dict[str, object]], page_width: float
) -> tuple[float, float] | None:
    """Find the widest word-free vertical gap in the middle of a page."""
    bin_width = 2.0
    bin_count = max(1, int(page_width / bin_width))
    occupied = [0] * bin_count

    for word in words:
        x0 = max(0.0, float(word["x0"]))
        x1 = min(page_width, float(word["x1"]))
        start = int(x0 / bin_width)
        end = min(bin_count - 1, int(x1 / bin_width))
        for bin_index in range(start, end + 1):
            occupied[bin_index] += 1

    candidates: list[tuple[float, int, int]] = []
    start: int | None = None
    for index, count in enumerate(occupied + [1]):
        if count == 0 and start is None:
            start = index
        elif count != 0 and start is not None:
            gap_start = start
            gap_end = index
            gap_width = (gap_end - gap_start) * bin_width
            gutter_center = ((gap_start + gap_end) / 2) * bin_width
            if (
                gap_width >= page_width * 0.03
                and page_width * 0.20 <= gutter_center <= page_width * 0.80
            ):
                candidates.append((gap_width, gap_start, gap_end))
            start = None

    if not candidates:
        return None
    _, gap_start, gap_end = max(candidates, key=lambda candidate: candidate[0])
    gutter_x = gap_start * bin_width
    gutter_width = (gap_end - gap_start) * bin_width
    return gutter_x, gutter_width


def _group_words_by_line(
    words: list[dict[str, object]], y_tolerance: float = 3.0
) -> list[list[dict[str, object]]]:
    """Group word dictionaries into lines using their top coordinates."""
    ordered = sorted(words, key=lambda word: (float(word["top"]), float(word["x0"])))
    lines: list[list[dict[str, object]]] = []
    for word in ordered:
        top = float(word["top"])
        if not lines:
            lines.append([word])
            continue
        line_top = sum(float(item["top"]) for item in lines[-1]) / len(lines[-1])
        if abs(top - line_top) <= y_tolerance:
            lines[-1].append(word)
        else:
            lines.append([word])
    for line in lines:
        line.sort(key=lambda word: float(word["x0"]))
    return lines


def _words_to_text(words: list[dict[str, object]]) -> str:
    """Convert whole word dictionaries into cleaned line text."""
    lines = _group_words_by_line(words)
    return "\n".join(
        " ".join(str(word["text"]) for word in line)
        for line in lines
        if line
    )


def parse_pdf(path: Path) -> str:
    """Extract clean text from a text-based PDF resume."""
    page_texts: list[str] = []
    with pdfplumber.open(str(path)) as pdf:
        for page in pdf.pages:
            pdfplumber_text = _pdf_column_text(page)
            pymupdf_text = _extract_pymupdf_page(str(path), len(page_texts))
            page_texts.append(
                pymupdf_text
                if _fragment_score(pymupdf_text) < _fragment_score(pdfplumber_text)
                else pdfplumber_text
            )

    text = remove_repeated_pdf_headers(page_texts)
    text = fix_whitespace(text)
    if not text:
        raise ValueError(SCANNED_PDF_ERROR)
    return text


def _extract_pymupdf_page(path: str, page_index: int) -> str:
    """Extract one page with PyMuPDF as a fallback/comparison source."""
    try:
        import pymupdf
    except ImportError:
        return ""

    with pymupdf.open(path) as document:
        if page_index >= len(document):
            return ""
        page = document[page_index]
        entries = page.get_text("words")
        grouped: dict[tuple[int, int], list[tuple[int, str]]] = {}
        for entry in entries:
            block_no = int(entry[5])
            line_no = int(entry[6])
            word_no = int(entry[7])
            grouped.setdefault((block_no, line_no), []).append((word_no, str(entry[4])))

        lines = []
        for key in sorted(grouped):
            words = [text for _, text in sorted(grouped[key])]
            lines.append(" ".join(words))
        return "\n".join(lines)


def _fragment_score(text: str) -> int:
    """Score text by suspicious very short fragments."""
    known = {
        "a", "b", "c", "c#", "c++", "d", "g", "go", "i", "it", "r", "sql",
        "ai", "ml", "ui", "ux", "ed", "hr", "k8s", "js", "nlp",
    }
    tokens = re.findall(r"[A-Za-z0-9+#.]+", text.lower())
    return sum(
        1
        for token in tokens
        if len(token) <= 2 and token not in known
    )


def remove_repeated_pdf_headers(page_texts: list[str]) -> str:
    """Remove repeated first/last lines across multi-page PDF text."""
    if len(page_texts) < 2:
        return "\n".join(page_texts)

    first_lines: dict[str, int] = {}
    last_lines: dict[str, int] = {}
    for page_text in page_texts:
        lines = [line.strip() for line in page_text.splitlines() if line.strip()]
        if not lines:
            continue
        first_lines[_normalize_header(lines[0])] = first_lines.get(_normalize_header(lines[0]), 0) + 1
        last_lines[_normalize_header(lines[-1])] = last_lines.get(_normalize_header(lines[-1]), 0) + 1

    repeated_headers = {
        line for line, count in first_lines.items()
        if count >= 2 and len(line) >= 3
    }
    repeated_footers = {
        line for line, count in last_lines.items()
        if count >= 2 and len(line) >= 3
    }

    cleaned_pages: list[str] = []
    for page_text in page_texts:
        lines = [line for line in page_text.splitlines() if line.strip()]
        if lines and _normalize_header(lines[0]) in repeated_headers:
            lines.pop(0)
        if lines and _normalize_header(lines[-1]) in repeated_footers:
            lines.pop()
        cleaned_pages.append("\n".join(lines))
    return "\n".join(cleaned_pages)


def get_pdf_layout_diagnostics(path: str | Path) -> list[dict[str, object]]:
    """Return gutter and suspicious-token diagnostics for each PDF page."""
    diagnostics: list[dict[str, object]] = []
    with pdfplumber.open(str(path)) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            words = page.extract_words(
                x_tolerance=1.5,
                y_tolerance=3,
                use_text_flow=False,
                keep_blank_chars=False,
            )
            gutter = find_page_gutter(words, float(page.width))
            text = _pdf_column_text(page)
            known = {
                "a", "b", "c", "c#", "c++", "d", "g", "go", "i", "it", "r",
                "sql", "ai", "ml", "ui", "ux", "ed", "hr", "k8s", "js", "nlp",
                "an", "bi", "in", "is", "no", "of", "on", "s", "to", "v",
            }
            tokens = sorted(set(re.findall(r"[A-Za-z0-9+#.]+", text.lower())))
            suspicious = [
                token for token in tokens
                if len(token) <= 2 and token not in known
            ]
            diagnostics.append({
                "page": page_number,
                "page_width": float(page.width),
                "gutter": gutter,
                "suspicious_tokens": suspicious,
            })
    return diagnostics


def parse_resume(path: str | Path) -> dict[str, object]:
    """Parse a PDF or DOCX resume and detect resume sections."""
    resume_path = Path(path)
    if not resume_path.exists():
        raise FileNotFoundError(f"resume file not found: {resume_path}")

    suffix = resume_path.suffix.lower()
    if suffix == ".pdf":
        raw_text = parse_pdf(resume_path)
    elif suffix == ".docx":
        raw_text = parse_docx(resume_path)
    else:
        raise ValueError("unsupported resume file type; use PDF or DOCX")
    if not raw_text:
        raise ValueError("resume contains no extractable text")
    return {"raw_text": raw_text, "sections": detect_sections(raw_text)}


def _normalize_header(line: str) -> str:
    """Convert a section-like line into a lookup key."""
    line = fix_whitespace(line).lower()
    line = re.sub(r"^[#•●▪◆·*\-–—]+\s*", "", line)
    line = line.strip(" :-")
    line = re.sub(r"\s+", " ", line)
    return line


def detect_sections(text: str) -> dict[str, str]:
    """Detect standard resume sections from their headings."""
    lookup: dict[str, str] = {}
    for section, aliases in SECTION_ALIASES.items():
        for alias in aliases:
            lookup[alias] = section

    boundary_headers = {
        "languages",
        "language",
        "contact",
        "contact information",
        "personal details",
        "interests",
        "references",
    }

    lines = text.splitlines()
    headings: list[tuple[int, str | None]] = []
    for index, line in enumerate(lines):
        normalized = _normalize_header(line)
        if len(normalized) > 60:
            continue
        section = lookup.get(normalized)
        if section:
            headings.append((index, section))
        elif normalized in boundary_headers:
            headings.append((index, None))

    sections: dict[str, str] = {}
    for heading_index, (line_index, section) in enumerate(headings):
        end_index = headings[heading_index + 1][0] if heading_index + 1 < len(headings) else len(lines)
        content = fix_whitespace("\n".join(lines[line_index + 1 : end_index]))
        if section and content:
            sections[section] = content
    return sections
