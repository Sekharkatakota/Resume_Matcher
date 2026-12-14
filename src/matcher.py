"""Canonical skill matching and ATS-style gap analysis."""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any


CANONICAL_ALIASES = {
    "oop": "object-oriented programming",
    "object oriented programming": "object-oriented programming",
    "object-oriented programming": "object-oriented programming",
    "rest": "rest apis",
    "rest api": "rest apis",
    "rest apis": "rest apis",
    "python developer": "python programming",
    "python programming": "python",
    "python": "python",
    "database": "sql",
    "databases": "sql",
    "sql database": "sql",
    "data structures": "dsa",
    "algorithms": "dsa",
    "data structures and algorithms": "dsa",
    "dsa": "dsa",
    "js": "javascript",
    "javascript": "javascript",
    "ml": "machine learning",
    "machine learning": "machine learning",
    "nlp": "natural language processing",
    "natural language processing": "natural language processing",
    "reactjs": "react.js",
}

GENERIC_NOISE = {
    "who", "required", "familiarity", "assist", "hands", "test", "knowledge",
    "understanding", "exposure", "opportunity", "participate", "collaborate",
    "motivated", "bi", "jul", "level", "keywords", "completion", "coaching",
    "basics", "employment type", "freshers", "qualification", "python intern",
    "location", "skills", "benefits", "development", "project", "office",
    "basic", "english", "hindi", "languages", "testing", "type", "enterprise",
}


def canonical_skill_name(value: str) -> str:
    """Normalize and merge one skill name."""
    name = re.sub(r"\s+", " ", str(value).strip().lower())
    name = re.sub(r"[^\w+#./-]", " ", name)
    name = re.sub(r"\s+", " ", name).strip(" .")
    return CANONICAL_ALIASES.get(name, name)


def _get(value: Any, key: str, default: Any = None) -> Any:
    """Read a Pydantic model or dictionary."""
    if isinstance(value, Mapping):
        return value.get(key, default)
    return getattr(value, key, default)


def _skill_records(values: Iterable[Any]) -> dict[str, dict[str, Any]]:
    """Canonicalize and merge skill records."""
    merged: dict[str, dict[str, Any]] = {}
    for value in values:
        raw = str(_get(value, "skill", "")).strip()
        canonical = canonical_skill_name(raw)
        if not canonical or canonical in GENERIC_NOISE:
            continue
        if canonical in {"c", "r"}:
            continue
        record = merged.setdefault(
            canonical,
            {
                "skill": canonical,
                "sections": set(),
                "mention_count": 0,
                "importance": _get(value, "importance"),
            },
        )
        section = str(_get(value, "section", "whole_document") or "whole_document")
        record["sections"].add(section)
        record["mention_count"] += int(_get(value, "mention_count", 1) or 1)
        importance = _get(value, "importance")
        if importance:
            record["importance"] = importance
    return merged


def _education_levels(values: Any) -> list[str]:
    """Read education levels from a key-points model or dictionary."""
    if values is None:
        return []
    if isinstance(values, Mapping):
        raw = values.get("education_level", [])
    else:
        raw = getattr(values, "education_level", [])
    return [canonical_skill_name(str(value).replace(".", "")) for value in (raw or [])]


def _jd_weight(importance: str | None) -> float:
    """Return required/preferred weights."""
    return 1.0 if (importance or "required").lower() == "required" else 0.5


def _suggestion(skill: str) -> dict[str, str]:
    """Create a truthful resume-placement suggestion."""
    return {
        "skill": skill,
        "where_to_add": "Skills section and, only if you have actually used it, an Experience or Projects bullet",
        "note": "only if you have actually used it",
    }


def match(
    resume_skills: Iterable[Any],
    jd_skills: Iterable[Any],
    resume_key_points: Any,
    jd_key_points: Any,
    similarity: Callable[[str, str], float] | None = None,
) -> dict[str, Any]:
    """Match resume skills against JD skills and calculate the ATS score."""
    resume = _skill_records(resume_skills)
    jd = _skill_records(jd_skills)

    matched: list[dict[str, Any]] = []
    partial: list[dict[str, Any]] = []
    missing_required: list[dict[str, Any]] = []
    missing_preferred: list[dict[str, Any]] = []
    weak_evidence: list[str] = []

    for skill, jd_record in jd.items():
        if skill in resume:
            resume_record = resume[skill]
            sections = resume_record["sections"]
            matched_record = {
                "skill": skill,
                "match_type": "exact",
                "importance": jd_record["importance"] or "required",
                "mention_count": jd_record["mention_count"],
                "resume_section": sorted(sections),
                "credit": 1.0,
            }
            matched.append(matched_record)
            if not (sections & {"experience", "projects"}):
                weak_evidence.append(skill)
            continue

        partial_score = 0.0
        if similarity is not None:
            scores = [float(similarity(skill, resume_skill)) for resume_skill in resume]
            partial_score = max(scores, default=0.0)
        if partial_score >= 0.80:
            nearest = max(
                resume,
                key=lambda resume_skill: float(similarity(skill, resume_skill)),
            )
            resume_sections = resume[nearest]["sections"]
            partial.append({
                "skill": skill,
                "matched_as": nearest,
                "match_type": "partial",
                "importance": jd_record["importance"] or "required",
                "mention_count": jd_record["mention_count"],
                "similarity": round(partial_score, 4),
                "resume_section": sorted(resume_sections),
                "credit": 0.6,
            })
            if not (resume_sections & {"experience", "projects"}):
                weak_evidence.append(skill)
            continue

        missing = _suggestion(skill)
        missing["importance"] = jd_record["importance"] or "required"
        missing["mention_count"] = jd_record["mention_count"]
        if missing["importance"] == "required":
            missing_required.append(missing)
        else:
            missing_preferred.append(missing)

    total_weight = 0.0
    earned_weight = 0.0
    for jd_skill, jd_record in jd.items():
        weight = _jd_weight(jd_record["importance"])
        total_weight += weight
        if jd_skill in resume:
            earned_weight += weight
        elif any(item["skill"] == jd_skill for item in partial):
            earned_weight += weight * 0.6

    coverage = earned_weight / total_weight if total_weight else 1.0

    evidence_count = len(matched) + len(partial)
    evidence_covered = evidence_count - len(set(weak_evidence))
    evidence = evidence_covered / evidence_count if evidence_count else 0.0

    resume_education = set(_education_levels(resume_key_points))
    jd_education = set(_education_levels(jd_key_points))
    education_match = 1.0 if not jd_education else float(
        bool(resume_education & jd_education)
    )

    ats_score = round(100 * (0.80 * coverage + 0.10 * evidence + 0.10 * education_match), 1)

    return {
        "ats_score": ats_score,
        "breakdown": {
            "skill_coverage": round(80 * coverage, 1),
            "evidence": round(10 * evidence, 1),
            "education_match": round(10 * education_match, 1),
        },
        "matched": matched,
        "partial": partial,
        "missing_required": missing_required,
        "missing_preferred": missing_preferred,
        "weak_evidence": weak_evidence,
    }
