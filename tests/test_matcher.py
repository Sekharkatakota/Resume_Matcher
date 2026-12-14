"""Regression tests for canonical skill matching."""

from src.matcher import canonical_skill_name, match


def skill(name: str, section: str = "skills", importance: str | None = None) -> dict:
    return {
        "skill": name,
        "section": section,
        "mention_count": 1,
        "importance": importance,
    }


def key_points(levels: list[str] | None = None) -> dict:
    return {"education_level": levels or []}


def test_alias_noise_and_c_standalone_rule() -> None:
    assert canonical_skill_name("OOP") == "object-oriented programming"
    assert canonical_skill_name("Object Oriented Programming") == "object-oriented programming"

    resume = [skill("object-oriented programming"), skill("C++")]
    jd = [
        skill("oop", importance="required"),
        skill("C++", importance="required"),
        skill("who", importance="required"),
    ]

    result = match(resume, jd, key_points(["B.Tech"]), key_points(["B.Tech"]))

    assert {item["skill"] for item in result["matched"]} == {
        "object-oriented programming",
        "c++",
    }
    assert "c" not in {item["skill"] for item in result["matched"]}
    assert "who" not in {item["skill"] for item in result["missing_required"]}


def test_missing_required_lowers_score_more_than_missing_preferred() -> None:
    resume = [skill("python")]
    required_result = match(
        resume,
        [skill("python", importance="required"), skill("sql", importance="required")],
        key_points(),
        key_points(),
    )
    preferred_result = match(
        resume,
        [skill("python", importance="required"), skill("sql", importance="preferred")],
        key_points(),
        key_points(),
    )

    assert required_result["ats_score"] < preferred_result["ats_score"]


def test_project_evidence_scores_higher_than_skills_only() -> None:
    jd = [skill("python", importance="required")]
    skills_only = match(
        [skill("python", "skills")],
        jd,
        key_points(),
        key_points(),
    )
    project_evidence = match(
        [skill("python", "projects")],
        jd,
        key_points(),
        key_points(),
    )

    assert project_evidence["ats_score"] > skills_only["ats_score"]
    assert "python" in skills_only["weak_evidence"]
    assert "python" not in project_evidence["weak_evidence"]


def test_partial_similarity_requires_threshold_and_credit() -> None:
    resume = [skill("machine learning")]
    jd = [skill("deep learning", importance="required")]

    below = match(resume, jd, key_points(), key_points(), lambda a, b: 0.79)
    above = match(resume, jd, key_points(), key_points(), lambda a, b: 0.85)

    assert below["partial"] == []
    assert above["partial"][0]["credit"] == 0.6


def test_c_and_r_regression() -> None:
    result = match(
        [skill("c++"), skill("r")],
        [skill("C++"), skill("R")],
        key_points(),
        key_points(),
    )

    assert "c" not in {item["skill"] for item in result["matched"]}
    assert "r" not in {item["skill"] for item in result["matched"]}
