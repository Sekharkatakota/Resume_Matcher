"""FastAPI backend for Resume Matcher."""

from __future__ import annotations

import json

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from src.config import ROLE_PROFILES_PATH
from src.extractor import extract_document
from src.matcher import match
from src.parsers import parse_uploaded_resume

from .schemas import AnalyzeResponse, HealthResponse, RolesResponse


app = FastAPI(title="Resume Matcher", version="1.0.0")
LEVELS = ["fresher", "experienced"]


def load_roles() -> dict[str, list[str]]:
    """Load target roles from the role profile artifact."""
    return json.loads(ROLE_PROFILES_PATH.read_text(encoding="utf-8"))


def role_jd(role: str, level: str) -> str:
    """Build a structured synthetic JD from a role preset."""
    profiles = load_roles()
    if role not in profiles:
        raise HTTPException(status_code=400, detail=f"unknown role preset: {role}")
    skills = profiles[role]
    required = ", ".join(skills[:10])
    preferred = ", ".join(skills[10:20])
    level_text = "entry-level fresher" if level == "fresher" else "experienced professional"
    text = (
        f"Job Title: {role}\n"
        f"Experience Level: {level_text}\n"
        f"Required Technical Skills: {required}\n"
    )
    if preferred:
        text += f"Preferred Skills: {preferred}\n"
    return text


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Return API health."""
    return HealthResponse(status="ok")


@app.get("/roles", response_model=RolesResponse)
def roles() -> RolesResponse:
    """Return available role presets and experience levels."""
    return RolesResponse(roles=sorted(load_roles()), levels=LEVELS)


@app.post("/analyze", response_model=AnalyzeResponse)
async def analyze(
    resume: UploadFile = File(...),
    jd_text: str = Form(default=""),
    role: str = Form(default=""),
    level: str = Form(default="fresher"),
) -> AnalyzeResponse:
    """Analyze a resume against pasted JD text or a role preset."""
    if level not in LEVELS:
        raise HTTPException(status_code=400, detail="level must be fresher or experienced")

    if not jd_text.strip() and not role.strip():
        raise HTTPException(
            status_code=400,
            detail="provide jd_text or select a role preset",
        )

    try:
        parsed_resume = parse_uploaded_resume(resume.filename or "", resume.file)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        if "scanned PDF" in str(exc):
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        raise HTTPException(status_code=400, detail=f"unable to parse resume: {exc}") from exc

    final_jd_text = jd_text.strip() or role_jd(role.strip(), level)
    resume_output = extract_document(
        str(parsed_resume["raw_text"]),
        parsed_resume["sections"] if isinstance(parsed_resume["sections"], dict) else {},
        is_jd=False,
    )
    jd_output = extract_document(
        final_jd_text,
        {"job_description": final_jd_text},
        is_jd=True,
    )

    result = match(
        resume_output.skills,
        jd_output.skills,
        resume_output.key_points,
        jd_output.key_points,
    )

    gap_records = []
    for group in ("missing_required", "missing_preferred"):
        for gap in result[group]:
            gap_records.append({
                "skill": gap["skill"],
                "where_to_add": gap["where_to_add"],
                "note": gap["note"],
                "importance": gap["importance"],
                "mention_count": gap["mention_count"],
            })

    return AnalyzeResponse(
        ats_score=result["ats_score"],
        breakdown=result["breakdown"],
        matched=result["matched"],
        partial=result["partial"],
        missing_required=result["missing_required"],
        missing_preferred=result["missing_preferred"],
        weak_evidence=result["weak_evidence"],
        per_gap_suggestions=gap_records,
        resume_key_points=resume_output.key_points.model_dump(),
        jd_key_points=jd_output.key_points.model_dump(),
    )
