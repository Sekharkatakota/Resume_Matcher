"""Build cleaned skills vocabulary and role profiles from the resume dataset."""

from __future__ import annotations

import ast
import json
import re
from collections import Counter
from pathlib import Path
from typing import Iterable

import pandas as pd

from .config import DATASET_PATH, ROLE_PROFILES_PATH, SKILLS_VOCAB_PATH


GENERIC_WORDS = {
    "access",
    "budget",
    "client",
    "clients",
    "process",
    "processes",
    "quality",
    "word",
}

ALIASES = {
    "nlp": "natural language processing",
    "ml": "machine learning",
    "js": "javascript",
    "ai": "artificial intelligence",
    "bi": "business intelligence",
    "aws": "amazon web services",
    "gcp": "google cloud platform",
    "k8s": "kubernetes",
}


def clean_skill(value: object) -> str:
    """Normalize one skill string."""
    text = str(value).strip().lower()
    text = re.sub(r"[\r\n\t]+", " ", text)
    text = re.sub(r"[^a-z0-9+#./ -]", " ", text)
    text = re.sub(r"\s+", " ", text).strip(" .,/;-")
    if not text:
        return ""
    if text in ALIASES:
        text = ALIASES[text]
    if text in GENERIC_WORDS:
        return ""
    if len(text.split()) > 4:
        return ""
    return text


def parse_skill_list(value: object) -> list[str]:
    """Parse the dataset's stringified Python list safely."""
    if not isinstance(value, str) or not value.strip():
        return []
    try:
        parsed = ast.literal_eval(value)
    except (SyntaxError, ValueError):
        return []
    if not isinstance(parsed, (list, tuple, set)):
        return []
    return [clean_skill(item) for item in parsed if str(item).strip()]


def split_skills_required(value: object) -> list[str]:
    """Split newline-separated job skill requirements."""
    if not isinstance(value, str) or not value.strip():
        return []
    items = re.split(r"\r?\n|[,;]", value)
    return [clean_skill(item) for item in items if clean_skill(item)]


def add_alias_terms(vocab: Iterable[str]) -> list[str]:
    """Include canonical skill names and aliases in the vocabulary."""
    terms = set(vocab)
    terms.update(ALIASES.keys())
    terms.update(ALIASES.values())
    return sorted(term for term in terms if term)


def build_vocabulary(df: pd.DataFrame) -> tuple[list[str], Counter[str]]:
    """Build a cleaned frequency-ranked skills vocabulary."""
    counts: Counter[str] = Counter()
    for value in df["skills"].dropna():
        counts.update(skill for skill in parse_skill_list(value) if skill)

    kept = Counter({skill: count for skill, count in counts.items() if count >= 2})
    vocab = add_alias_terms(kept.keys())
    return vocab, kept


def build_role_profiles(df: pd.DataFrame) -> dict[str, list[str]]:
    """Build the most common required skills for each role."""
    role_col = next(
        (column for column in df.columns if column.lstrip("\ufeff") == "job_position_name"),
        None,
    )
    if role_col is None:
        raise KeyError("job_position_name column is missing")

    df = df.rename(columns={role_col: "job_position_name"})
    profiles: dict[str, list[str]] = {}
    for role, group in df.groupby("job_position_name", dropna=True):
        counts: Counter[str] = Counter()
        for value in group["skills_required"].dropna():
            counts.update(split_skills_required(value))
        role_name = str(role).strip()
        if role_name:
            profiles[role_name] = [skill for skill, _ in counts.most_common(30)]
    return dict(sorted(profiles.items()))


def save_json(path: Path, payload: object) -> None:
    """Save JSON with a stable, human-readable format."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def main() -> None:
    """Load the dataset and generate Step 1 JSON artifacts."""
    df = pd.read_csv(DATASET_PATH)
    df.columns = [column.lstrip("\ufeff") for column in df.columns]

    vocab, frequency = build_vocabulary(df)
    role_profiles = build_role_profiles(df)

    save_json(SKILLS_VOCAB_PATH, vocab)
    save_json(ROLE_PROFILES_PATH, role_profiles)

    print(f"Dataset rows: {len(df)}")
    print(f"Cleaned vocabulary count: {len(vocab)}")
    print("Top 30:")
    for rank, (skill, count) in enumerate(frequency.most_common(30), start=1):
        print(f"{rank:2d}. {skill}: {count}")
    print(f"Roles: {len(role_profiles)}")
    print(f"Saved: {SKILLS_VOCAB_PATH}")
    print(f"Saved: {ROLE_PROFILES_PATH}")


if __name__ == "__main__":
    main()
