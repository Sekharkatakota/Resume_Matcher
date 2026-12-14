"""Skill and key-point extraction for resumes and job descriptions."""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

import spacy
from pydantic import BaseModel, Field
from spacy.matcher import PhraseMatcher

from .config import SKILLS_VOCAB_PATH


class ExtractedSkill(BaseModel):
    """One confirmed skill extracted from text."""

    skill: str
    section: str
    mention_count: int = Field(ge=1)
    importance: str | None = None


class CandidateSkill(BaseModel):
    """One possible skill noun phrase not confirmed by the vocabulary."""

    skill: str
    section: str
    mention_count: int = Field(ge=1)


class KeyPoints(BaseModel):
    """Structured key points extracted from resume or job text."""

    years_of_experience: list[str] = Field(default_factory=list)
    education_level: list[str] = Field(default_factory=list)
    education_fields: list[str] = Field(default_factory=list)
    job_titles: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    quantified_achievement_count: int = 0


class ExtractedDocument(BaseModel):
    """Typed extraction output for a resume or JD."""

    skills: list[ExtractedSkill] = Field(default_factory=list)
    candidate_skills: list[CandidateSkill] = Field(default_factory=list)
    key_points: KeyPoints = Field(default_factory=KeyPoints)


SPECIAL_SKILL_PATTERNS = {
    "c++": re.compile(r"(?<![\w#+])c\+\+(?![\w])", re.I),
    "c#": re.compile(r"(?<![\w#+])c\#(?![\w])", re.I),
    ".net": re.compile(r"(?<![\w])\.net(?![\w])", re.I),
    "node.js": re.compile(r"(?<![\w])node\.js(?![\w])", re.I),
    "ci/cd": re.compile(r"\bci\s*/\s*cd\b", re.I),
    "scikit-learn": re.compile(r"\bscikit[\s-]+learn\b", re.I),
    "react.js": re.compile(r"(?<![\w])react\.js(?![\w])", re.I),
}

SHORT_SKILLS = {"c", "r"}
ACTION_VERBS = {
    "achieved", "automated", "built", "created", "designed", "developed",
    "implemented", "improved", "increased", "integrated", "managed",
    "optimized", "led", "launched", "reduced", "resolved", "delivered",
    "deployed", "tested", "trained", "collaborated", "analyzed",
    "analysed", "maintained", "engineered", "generated", "migrated",
}
GENERIC_CANDIDATES = {
    "ability", "experience", "work", "company", "role", "team", "year",
    "years", "business", "project", "projects", "skill", "skills",
    "candidate", "application", "applications",
}
PREFERRED_CUES = (
    "preferred", "nice to have", "bonus", "plus", "optional", "added advantage",
)
REQUIRED_CUES = ("must", "required", "mandatory", "minimum", "need to", "needs")
GENERIC_SKILL_TERMS = GENERIC_CANDIDATES | {
    "access", "basic", "benefits", "business requirements", "dec", "development",
    "enterprise", "english", "hindi", "languages", "office", "project",
    "real-time", "scripts", "solutions", "testing", "type",
    "who", "required", "familiarity", "assist", "hands", "test", "knowledge",
    "understanding", "exposure", "opportunity", "participate", "collaborate",
    "motivated", "bi", "jul", "level", "keywords", "completion", "coaching",
    "basics", "employment type", "freshers", "qualification", "python intern",
    "location",
}


@lru_cache(maxsize=1)
def load_nlp():
    """Load and cache the spaCy model."""
    return spacy.load("en_core_web_sm")


@lru_cache(maxsize=1)
def load_vocabulary(path: str | None = None) -> tuple[str, ...]:
    """Load and cache the cleaned skills vocabulary."""
    vocab_path = Path(path or SKILLS_VOCAB_PATH)
    values = json.loads(vocab_path.read_text(encoding="utf-8"))
    return tuple(sorted({
        str(value).strip().lower()
        for value in values
        if str(value).strip()
    }))


def normalize_skill(text: str) -> str:
    """Normalize whitespace and common skill aliases."""
    normalized = re.sub(r"\s+", " ", text.strip().lower())
    aliases = {
        "js": "javascript",
        "ml": "machine learning",
        "nlp": "natural language processing",
        "reactjs": "react.js",
        "oop": "object-oriented programming",
        "object oriented programming": "object-oriented programming",
        "rest": "rest apis",
        "python developer": "python programming",
        "python": "python",
        "databases": "sql",
        "database": "sql",
        "data structures": "dsa",
        "algorithms": "dsa",
        "data structures and algorithms": "dsa",
    }
    return aliases.get(normalized, normalized)


def is_skills_like_context(text: str, match_start: int, match_end: int) -> bool:
    """Require C/R to appear near skills context or skill delimiters."""
    before = text[max(0, match_start - 50):match_start].lower()
    after = text[match_end:match_end + 50].lower()
    context = before + " " + after
    token = text[match_start:match_end].strip().lower()
    if token not in SHORT_SKILLS:
        return True

    if re.search(
        r"\b(skills|technologies|technical|programming|tools|data|analytics|ai|ml|"
        r"machine learning|preferred|required)\b",
        context,
    ):
        return True
    neighborhood = text[max(0, match_start - 20):match_end + 20]
    return bool(re.search(r"[,;|/]\s*[cr]\s*(?:[,;|/]|$)", neighborhood, re.I))


def _best_origin(raw_text: str, char_offset: int, sections: dict[str, str]) -> str:
    """Find the section containing a character offset."""
    for section, content in sections.items():
        if content:
            section_start = raw_text.find(content)
            if section_start >= 0 and section_start <= char_offset <= section_start + len(content):
                return section
    return "whole_document"


def _origin_for_skill(text: str, skill: str, sections: dict[str, str]) -> str:
    """Find the preferred section origin for a regex skill."""
    for section in ("skills", "experience", "projects", "education", "certifications", "summary"):
        content = sections.get(section, "")
        if re.search(re.escape(skill), content, re.I):
            return section
    return "whole_document"


def _regex_skill_hits(text: str) -> list[str]:
    """Find special and short skill patterns."""
    hits: list[str] = []
    for skill, pattern in SPECIAL_SKILL_PATTERNS.items():
        hits.extend(skill for _ in pattern.finditer(text))

    for skill in SHORT_SKILLS:
        pattern = re.compile(rf"(?<![\w]){re.escape(skill)}(?![\w])", re.I)
        for match in pattern.finditer(text):
            if is_skills_like_context(text, match.start(), match.end()):
                hits.append(skill)
    return hits


def find_confirmed_skills(
    text: str,
    sections: dict[str, str],
    vocab: tuple[str, ...],
) -> list[ExtractedSkill]:
    """Find vocabulary skills with spaCy PhraseMatcher and regex fallbacks."""
    nlp = load_nlp()
    matcher = PhraseMatcher(nlp.vocab, attr="LOWER")
    matcher.add("SKILLS", [nlp.make_doc(skill) for skill in vocab])
    doc = nlp.make_doc(text)

    counts: dict[str, Counter[str]] = defaultdict(Counter)
    for _, start, end in matcher(doc):
        skill = normalize_skill(doc[start:end].text)
        if skill not in vocab or skill in GENERIC_SKILL_TERMS:
            continue
        if skill in SHORT_SKILLS:
            char_end = doc[end - 1].idx + len(doc[end - 1])
            if not is_skills_like_context(text, doc[start].idx, char_end):
                continue
        origin = _best_origin(text, doc[start].idx, sections)
        counts[skill][origin] += 1

    for skill in _regex_skill_hits(text):
        if skill not in vocab and skill not in SPECIAL_SKILL_PATTERNS:
            continue
        counts[skill][_origin_for_skill(text, skill, sections)] += 1

    results = [
        ExtractedSkill(
            skill=skill,
            section=origin_counts.most_common(1)[0][0],
            mention_count=sum(origin_counts.values()),
        )
        for skill, origin_counts in counts.items()
    ]
    return sorted(results, key=lambda item: (-item.mention_count, item.skill))


def find_candidate_skills(
    text: str,
    sections: dict[str, str],
    confirmed: set[str],
) -> list[CandidateSkill]:
    """Extract noun phrases not confirmed by the skills vocabulary."""
    nlp = load_nlp()
    doc = nlp(text)
    counts: dict[str, Counter[str]] = defaultdict(Counter)

    for chunk in doc.noun_chunks:
        candidate = normalize_skill(chunk.text)
        candidate = re.sub(r"^[^\w+#.]+|[^\w+#.]+$", "", candidate)
        if not candidate or len(candidate) > 80 or len(candidate.split()) > 4:
            continue
        if candidate in confirmed or candidate in GENERIC_CANDIDATES:
            continue
        if candidate in GENERIC_SKILL_TERMS:
            continue
        if re.match(r"^(a|an|the|that|this|any|all|basic|good|new)\b", candidate):
            continue
        if len(candidate) <= 2 and candidate not in SPECIAL_SKILL_PATTERNS:
            continue
        if not any(character.isalpha() for character in candidate):
            continue
        origin = _best_origin(text, chunk.start_char, sections)
        counts[candidate][origin] += 1

    results = [
        CandidateSkill(
            skill=candidate,
            section=origin_counts.most_common(1)[0][0],
            mention_count=sum(origin_counts.values()),
        )
        for candidate, origin_counts in counts.items()
    ]
    return sorted(results, key=lambda item: (-item.mention_count, item.skill))[:50]


def extract_years(text: str) -> list[str]:
    """Extract common experience-year expressions."""
    patterns = (
        r"\b\d+\s*(?:\+)?\s*(?:to|-)\s*\d+\s*(?:years?|yrs?)\b",
        r"\b\d+\+\s*(?:years?|yrs?)\b",
        r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten)\s*(?:years?|yrs?)\b",
        r"\b\d+\s*(?:years?|yrs?)\b",
    )
    values: list[str] = []
    for pattern in patterns:
        values.extend(match.group(0) for match in re.finditer(pattern, text, re.I))
    return list(dict.fromkeys(values))


def extract_key_points(raw_text: str, sections: dict[str, str]) -> KeyPoints:
    """Extract experience, education, roles, certifications, and responsibilities."""
    level_pattern = (
        r"\b(?:ph\.?\s*d(?:egree)?|doctorate|master(?:'s)?|mba|m\.?tech|"
        r"m\.?s\.?|bachelor(?:'s)?|b\.?tech|b\.?e\.?|b\.?sc|associate(?:'s)?|diploma)\b"
    )
    levels = list(dict.fromkeys(
        match.group(0).strip()
        for match in re.finditer(level_pattern, raw_text, re.I)
    ))

    field_pattern = (
        r"\b(?:computer science|information technology|software engineering|"
        r"data science|artificial intelligence|machine learning|electronics|"
        r"business administration|accounting|finance|mechanical engineering|"
        r"civil engineering)\b"
    )
    fields: list[str] = []
    for match in re.finditer(field_pattern, raw_text, re.I):
        value = match.group(0).strip()
        if value.lower() not in {field.lower() for field in fields}:
            fields.append(value)

    title_pattern = (
        r"\b(?:software|python|java|data|backend|full stack|devops|machine learning|"
        r"ai|web|project|product|business|senior|lead|junior|associate)\s+"
        r"(?:engineer|developer|analyst|architect|manager|scientist|consultant|intern)\b"
    )
    titles: list[str] = []
    for match in re.finditer(title_pattern, raw_text, re.I):
        title = re.sub(r"\s+", " ", match.group(0)).strip()
        if title not in titles:
            titles.append(title)

    certification_lines: list[str] = []
    for line in sections.get("certifications", "").splitlines():
        cleaned = re.sub(r"^[\-•●▪◆·*]+\s*", "", line).strip()
        if cleaned:
            certification_lines.append(cleaned)

    responsibilities: list[str] = []
    for section in ("experience", "projects", "summary"):
        for line in sections.get(section, "").splitlines():
            cleaned = re.sub(r"^[\-•●▪◆·*]+\s*", "", line).strip()
            first_word = re.match(r"([A-Za-z]+)", cleaned)
            if first_word and first_word.group(1).lower() in ACTION_VERBS:
                responsibilities.append(cleaned)
    responsibilities = list(dict.fromkeys(responsibilities))[:5]

    quantified = len(re.findall(
        r"(?:\b\d+(?:\.\d+)?\s*(?:%|million|billion|k|users?|customers?|projects?)\b"
        r"|\b(?:increased|reduced|improved|grew|achieved)\b[^.\n]*\b\d+(?:\.\d+)?%?\b)",
        raw_text,
        re.I,
    ))

    return KeyPoints(
        years_of_experience=extract_years(raw_text),
        education_level=levels,
        education_fields=fields,
        job_titles=titles,
        certifications=certification_lines,
        responsibilities=responsibilities,
        quantified_achievement_count=quantified,
    )


def jd_skill_importance(text: str, skill: str) -> str:
    """Tag a JD skill as required or preferred from sentence context."""
    required = False
    preferred = False
    key_skills_pos = re.search(r"(?im)^\s*key skills\s*$", text)
    bottom_text = text[key_skills_pos.start():] if key_skills_pos else ""
    required_pos = re.search(r"(?im)^\s*(required technical skills|key responsibilities)\s*$", text)
    required_text = ""
    if required_pos:
        required_end = key_skills_pos.start() if key_skills_pos else len(text)
        required_text = text[required_pos.start():required_end]

    if skill in SHORT_SKILLS:
        pattern = re.compile(rf"(?<![\w]){re.escape(skill)}(?![\w])", re.I)
    else:
        pattern = re.compile(re.escape(skill), re.I)

    if pattern.search(required_text):
        return "required"
    if bottom_text and pattern.search(bottom_text):
        preferred = True

    for sentence in re.split(r"[.!?\n]+", text):
        if not pattern.search(sentence):
            continue
        lowered = sentence.lower()
        if any(cue in lowered for cue in PREFERRED_CUES):
            preferred = True
        if any(cue in lowered for cue in REQUIRED_CUES):
            required = True
    if required:
        return "required"
    if preferred:
        return "preferred"
    return "required"


def count_skill_mentions(text: str, skill: str) -> int:
    """Count mention occurrences for a JD skill."""
    if skill in SHORT_SKILLS:
        pattern = re.compile(rf"(?<![\w]){re.escape(skill)}(?![\w])", re.I)
        return sum(
            1
            for match in pattern.finditer(text)
            if is_skills_like_context(text, match.start(), match.end())
        )
    if skill in SPECIAL_SKILL_PATTERNS:
        count = len(SPECIAL_SKILL_PATTERNS[skill].findall(text))
        return max(count, 1)
    count = len(re.findall(re.escape(skill), text, re.I))
    return max(count, 1)


def extract_document(
    raw_text: str,
    sections: dict[str, str] | None = None,
    *,
    is_jd: bool = False,
    vocab_path: str | None = None,
) -> ExtractedDocument:
    """Run resume or JD extraction and return typed Pydantic models."""
    text = re.sub(r"\r\n?", "\n", raw_text).strip()
    section_map = sections or {}
    vocab = load_vocabulary(vocab_path)
    skills = find_confirmed_skills(text, section_map, vocab)

    if is_jd:
        for skill in skills:
            skill.importance = jd_skill_importance(text, skill.skill)
            skill.mention_count = count_skill_mentions(text, skill.skill)

    confirmed = {skill.skill for skill in skills}
    candidates = find_candidate_skills(text, section_map, confirmed)
    key_points = extract_key_points(text, section_map)
    return ExtractedDocument(
        skills=skills,
        candidate_skills=candidates,
        key_points=key_points,
    )
