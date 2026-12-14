"""Central project configuration."""

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
DATASET_PATH = DATA_DIR / "resume_data.csv"
SKILLS_VOCAB_PATH = DATA_DIR / "skills_vocab.json"
ROLE_PROFILES_PATH = DATA_DIR / "role_profiles.json"

