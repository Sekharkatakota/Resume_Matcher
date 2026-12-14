"""Tests for pure Streamlit display helpers."""

from app.view_helpers import build_report, group_missing, score_band


def test_score_band_boundaries() -> None:
    assert score_band(49) == "red"
    assert score_band(50) == "amber"
    assert score_band(75) == "amber"
    assert score_band(76) == "green"


def test_group_missing_required_before_preferred() -> None:
    required = [{"skill": "python"}]
    preferred = [{"skill": "docker"}]
    assert [item["skill"] for item in group_missing(required, preferred)] == [
        "python",
        "docker",
    ]


def test_build_report_contains_all_missing_skills() -> None:
    result = {
        "ats_score": 72,
        "breakdown": {"skill_coverage": 60},
        "matched": [],
        "partial": [],
        "missing_required": [{"skill": "python", "where_to_add": "Skills", "note": "if used"}],
        "missing_preferred": [{"skill": "docker", "where_to_add": "Projects", "note": "if used"}],
        "weak_evidence": ["python"],
    }

    report = build_report(result, timestamp="2026-12-14T00:00:00+00:00")
    assert report["timestamp"] == "2026-12-14T00:00:00+00:00"
    assert report["ats_score"] == 72
    assert report["missing_required"][0]["skill"] == "python"
    assert report["missing_preferred"][0]["skill"] == "docker"
