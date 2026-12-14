"""Pure Streamlit display and report helpers."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Iterable, Mapping


def score_band(score: float) -> str:
    """Map an ATS score to a red, amber, or green band."""
    if score < 50:
        return "red"
    if score <= 75:
        return "amber"
    return "green"


def group_missing(
    missing_required: Iterable[Mapping[str, Any]],
    missing_preferred: Iterable[Mapping[str, Any]],
) -> list[Mapping[str, Any]]:
    """Return missing gaps with required first, preserving input order."""
    required = list(missing_required)
    preferred = list(missing_preferred)
    return required + preferred


def build_report(result: dict[str, Any], timestamp: str | None = None) -> dict[str, Any]:
    """Build a privacy-safe JSON report without resume or JD text."""
    return {
        "timestamp": timestamp or datetime.now(timezone.utc).isoformat(),
        "ats_score": result.get("ats_score"),
        "breakdown": result.get("breakdown", {}),
        "matched": result.get("matched", []),
        "partial": result.get("partial", []),
        "missing_required": result.get("missing_required", []),
        "missing_preferred": result.get("missing_preferred", []),
        "weak_evidence": result.get("weak_evidence", []),
    }


def plain_text_report(report: dict[str, Any]) -> str:
    """Render the privacy-safe report as plain text."""
    lines = [
        "Resume Matcher Report",
        f"Timestamp: {report.get('timestamp', '')}",
        f"ATS score: {report.get('ats_score', 0)}",
        "",
        "Breakdown:",
    ]
    breakdown = report.get("breakdown", {})
    for name, value in breakdown.items():
        lines.append(f"- {name}: {value}")

    lines.extend(["", "Matched:"])
    for item in report.get("matched", []):
        lines.append(f"- {item.get('skill', '')}")

    lines.extend(["", "Partial:"])
    for item in report.get("partial", []):
        lines.append(
            f"- {item.get('skill', '')} (similar to {item.get('matched_as', '')})"
        )

    lines.extend(["", "Missing required:"])
    for item in report.get("missing_required", []):
        lines.append(
            f"- {item.get('skill', '')}: {item.get('where_to_add', '')}. "
            f"{item.get('note', '')}"
        )

    lines.extend(["", "Missing preferred:"])
    for item in report.get("missing_preferred", []):
        lines.append(
            f"- {item.get('skill', '')}: {item.get('where_to_add', '')}. "
            f"{item.get('note', '')}"
        )

    lines.extend(["", "Weak evidence:"])
    for skill in report.get("weak_evidence", []):
        lines.append(f"- {skill}: show this in a project or experience bullet.")

    return "\n".join(lines)
