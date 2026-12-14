"""Pydantic request and response schemas for the API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Health status."""

    status: Literal["ok"] = "ok"


class RolesResponse(BaseModel):
    """Available role presets and experience levels."""

    roles: list[str]
    levels: list[Literal["fresher", "experienced"]]


class GapSuggestion(BaseModel):
    """A missing-skill recommendation."""

    skill: str
    where_to_add: str
    note: str
    importance: Literal["required", "preferred"]
    mention_count: int = Field(ge=1)


class MatchRecord(BaseModel):
    """A matched or partially matched skill."""

    skill: str
    match_type: Literal["exact", "partial"]
    importance: Literal["required", "preferred"]
    mention_count: int = Field(ge=1)
    credit: float = Field(ge=0.0, le=1.0)


class AnalyzeResponse(BaseModel):
    """Complete Resume Matcher analysis result."""

    ats_score: float
    breakdown: dict[str, float]
    matched: list[dict[str, Any]]
    partial: list[dict[str, Any]]
    missing_required: list[dict[str, Any]]
    missing_preferred: list[dict[str, Any]]
    weak_evidence: list[str]
    per_gap_suggestions: list[GapSuggestion]
    resume_key_points: dict[str, Any]
    jd_key_points: dict[str, Any]
