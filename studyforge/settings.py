"""Central configuration, model catalog, and study studio presets for StudyForge AI."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DEFAULT_DB_PATH = DATA_DIR / "studyforge.db"

SUPPORTED_MODELS: list[str] = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.5-pro",
]

STUDY_SUBJECTS: list[str] = [
    "Computer Science",
    "Python Programming",
    "Data Structures & Algorithms",
    "Database Systems (DBMS)",
    "Operating Systems",
    "Computer Networks",
    "Mathematics",
    "Physics",
    "Chemistry",
    "Machine Learning & AI",
    "General Studies",
    "Custom Topic",
]

STUDY_PERSONAS: dict[str, str] = {
    "Concept Builder": "Clear intuition, real-world analogies, and step-by-step mental models.",
    "Socratic Coach": "Guides you with targeted questions and hints before revealing the full answer.",
    "Exam Strategist": "Structured, high-yield answers formatted for 2-mark, 5-mark, and 10-mark questions.",
    "Code Reviewer": "Debugs code, explains root causes, and analyzes time/space complexity.",
    "Problem Workshop": "Generates practice problems with progressive hints and solution checks.",
}

DEPTH_LEVELS: list[str] = ["Foundational", "Intermediate", "Advanced"]
ACADEMIC_TIERS: list[str] = ["High School", "Undergraduate", "Postgraduate / Competitive"]


@dataclass(frozen=True)
class StudioConfig:
    """Immutable runtime configuration loaded from environment variables."""

    api_key: str
    model: str
    db_path: Path


def load_studio_config(db_path: Path | None = None) -> StudioConfig:
    """Load environment configuration from `.env` and process env."""
    load_dotenv(ROOT_DIR / ".env", override=False)
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", SUPPORTED_MODELS[0]).strip() or SUPPORTED_MODELS[0]
    resolved_db = db_path or DEFAULT_DB_PATH
    resolved_db.parent.mkdir(parents=True, exist_ok=True)
    return StudioConfig(api_key=api_key, model=model, db_path=resolved_db)
