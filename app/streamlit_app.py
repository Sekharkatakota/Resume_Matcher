"""Streamlit frontend for Resume Matcher."""

from __future__ import annotations

import json

import streamlit as st

from app.client import APIClientError, analyze, get_roles, health
from app.view_helpers import (
    build_report,
    group_missing,
    plain_text_report,
    score_band,
)


DEFAULT_API_URL = "http://localhost:8000"


def chips(items: list[str], color: str) -> None:
    """Render simple text chips."""
    if not items:
        st.write("None")
        return
    for item in items:
        st.markdown(
            f'<span style="display:inline-block;margin:3px;padding:5px 9px;'
            f'border-radius:12px;background:{color};color:white;">{item}</span>',
            unsafe_allow_html=True,
        )


st.set_page_config(page_title="Resume Matcher", page_icon="📄", layout="wide")
st.title("Resume Matcher")
st.caption("Compare a resume with a job description and identify ATS gaps.")

with st.sidebar:
    st.header("Settings")
    api_url = st.text_input("API URL", value=DEFAULT_API_URL)
    level = st.selectbox("Target level", ["fresher", "experienced"], index=0)

    try:
        health(api_url)
        st.success("API online")
    except Exception:
        st.error(
            "Backend not reachable. Start it with:\n\n"
            "`uvicorn api.main:app --reload`"
        )

    roles: list[str] = []
    try:
        roles_payload = get_roles(api_url)
        roles = roles_payload.get("roles", [])
    except Exception:
        pass

    role = st.selectbox("Role preset", [""] + roles)

uploaded = st.file_uploader(
    "Upload resume",
    type=["pdf", "docx", "txt"],
)

jd_default = ""
if role:
    try:
        roles_payload = get_roles(api_url)
        jd_default = role
    except Exception:
        jd_default = role

jd_text = st.text_area(
    "Job description",
    value=jd_default,
    height=220,
    placeholder="Paste the job description here...",
)

analyze_button = st.button(
    "Analyze",
    type="primary",
    disabled=uploaded is None or not jd_text.strip(),
)

if analyze_button:
    try:
        with st.spinner("Analyzing resume and job description..."):
            file_bytes = uploaded.getvalue()
            result = analyze(
                api_url,
                filename=uploaded.name,
                file_bytes=file_bytes,
                jd_text="" if jd_text.strip() == role else jd_text,
                role=role if jd_text.strip() == role else "",
                level=level,
                mime_type=uploaded.type or "application/octet-stream",
            )
        st.session_state["resume_matcher_result"] = result
    except APIClientError as exc:
        if str(exc) == "Backend not reachable":
            st.error(
                "Backend not reachable. Start it with:\n\n"
                "`uvicorn api.main:app --reload`"
            )
        else:
            st.error(str(exc))
    except Exception:
        st.error("Unable to analyze the upload. Check the API response and try again.")

if "resume_matcher_result" in st.session_state:
    result = st.session_state["resume_matcher_result"]
    score = float(result.get("ats_score", 0))
    band = score_band(score)
    band_color = {"red": "#d9534f", "amber": "#f0ad4e", "green": "#5cb85c"}[band]

    st.markdown("---")
    st.metric("ATS score", f"{score:.1f}")
    st.progress(max(0.0, min(score / 100.0, 1.0)))
    st.markdown(
        f'<div style="height:10px;border-radius:5px;background:{band_color};"></div>',
        unsafe_allow_html=True,
    )

    breakdown = result.get("breakdown", {})
    cols = st.columns(3)
    cols[0].metric("Skill coverage", breakdown.get("skill_coverage", 0))
    cols[1].metric("Evidence", breakdown.get("evidence", 0))
    cols[2].metric("Education", breakdown.get("education_match", 0))

    matched_tab, missing_tab, weak_tab, key_tab = st.tabs(
        ["Matched", "Missing", "Weak evidence", "Key points"]
    )

    with matched_tab:
        matched_names = [
            str(item["skill"])
            for item in result.get("matched", [])
        ]
        partial_names = [
            f"{item['skill']} (similar to {item.get('matched_as', '')})"
            for item in result.get("partial", [])
        ]
        st.subheader("Matched")
        chips(matched_names, "#5cb85c")
        st.subheader("Partial")
        chips(partial_names, "#f0ad4e")

    with missing_tab:
        missing = group_missing(
            result.get("missing_required", []),
            result.get("missing_preferred", []),
        )
        if not missing:
            st.success("No missing gaps found.")
        for gap in missing:
            importance = gap.get("importance", "required")
            with st.expander(
                f"{gap.get('skill', '')} - {importance}",
                expanded=importance == "required",
            ):
                st.write(gap.get("where_to_add", ""))
                st.caption(gap.get("note", ""))

    with weak_tab:
        weak = result.get("weak_evidence", [])
        if not weak:
            st.success("No weak-evidence skills found.")
        for skill in weak:
            st.warning(
                f"{skill}: show this in a project or experience bullet."
            )

    with key_tab:
        resume_key_points = result.get("resume_key_points", {})
        jd_key_points = result.get("jd_key_points", {})
        left, right = st.columns(2)
        with left:
            st.subheader("Resume")
            st.json(resume_key_points)
        with right:
            st.subheader("Job description")
            st.json(jd_key_points)

    st.markdown("---")
    report = build_report(result)
    report_json = json.dumps(report, indent=2, ensure_ascii=False)
    report_text = plain_text_report(report)
    download_col, text_col = st.columns(2)
    with download_col:
        st.download_button(
            "Download report (JSON)",
            data=report_json,
            file_name="resume_matcher_report.json",
            mime="application/json",
        )
    with text_col:
        st.download_button(
            "Download report (TXT)",
            data=report_text,
            file_name="resume_matcher_report.txt",
            mime="text/plain",
        )

st.markdown("---")
st.caption("Uploads are processed in memory and are not stored.")
