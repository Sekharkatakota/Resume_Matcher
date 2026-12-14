"""Tests for the resume and JD extractor."""

from src.extractor import extract_document


def test_special_skills_and_context_gated_short_skills() -> None:
    jd = """
Required: C++, .NET, Node.js, CI/CD, scikit-learn, React.js.
Preferred: R in a machine learning environment.
"""

    result = extract_document(jd, {"skills": jd}, is_jd=True)
    names = {skill.skill for skill in result.skills}

    assert "c++" in names
    assert ".net" in names
    assert "node.js" in names
    assert "ci/cd" in names
    assert "scikit-learn" in names
    assert "react.js" in names
    assert "r" in names
    assert {skill.importance for skill in result.skills if skill.skill == "r"} == {"preferred"}


def test_stray_r_and_c_not_detected_outside_context() -> None:
    text = "R delivered C to the group."

    result = extract_document(text, {"summary": text}, is_jd=False)
    names = {skill.skill for skill in result.skills}

    assert "r" not in names
    assert "c" not in names


def test_required_and_preferred_importance() -> None:
    jd = """
Required: Python and SQL.
Nice to have: Docker or Kubernetes.
"""

    result = extract_document(jd, {"skills": jd}, is_jd=True)
    by_name = {skill.skill: skill for skill in result.skills}

    assert by_name["python"].importance == "required"
    assert by_name["sql"].importance == "required"
    assert by_name["docker"].importance == "preferred"


def test_added_advantage_is_preferred() -> None:
    jd = "Knowledge of HTML, CSS, and JavaScript is an added advantage."

    result = extract_document(jd, {"skills": jd}, is_jd=True)
    by_name = {skill.skill: skill for skill in result.skills}

    assert by_name["html"].importance == "preferred"


def test_key_skills_block_is_preferred_and_generic_terms_removed() -> None:
    jd = """
Required Technical Skills
Python and SQL.

Key Skills
Docker, React.js, Kubernetes
"""

    result = extract_document(jd, {"job_description": jd}, is_jd=True)
    by_name = {skill.skill: skill for skill in result.skills}

    assert by_name["python"].importance == "required"
    assert by_name["sql"].importance == "required"
    assert by_name["docker"].importance == "preferred"
    assert "required" not in by_name
    assert "familiarity" not in by_name
