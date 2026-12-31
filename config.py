"""Central configuration for ThinkTrack AI."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = Path(os.getenv("THINKTRACK_DB", BASE_DIR / "thinktrack.db"))

DEFAULT_TOPIC = "digestive"
DIFFICULTY_LABELS = {1: "Easy", 2: "Medium", 3: "Difficult"}

# How sure is the student? (shown as friendly choices, stored as 0-100)
CONFIDENCE_CHOICES = {
    "🤔 Just guessing": 20,
    "😕 Not very sure": 45,
    "🙂 Pretty sure": 70,
    "😎 Very sure": 90,
}
CONF_LOW = 40
CONF_HIGH = 70

# Reasoning rubric thresholds (share of key concepts covered)
REASON_GOOD = 0.67
REASON_PARTIAL = 0.34

# Attempts allowed
MAX_ATTEMPTS_PRACTICE = 3
MAX_ATTEMPTS_SIMILAR = 2

# Diagnostic and post assessments tell the student right/wrong straight away
# (but never show the answer or hints). The AI-free challenge shows results at the end.
ASSESSMENT_INSTANT_FEEDBACK = True

# Practice questions completed before the post-assessment and challenge unlock
POST_UNLOCK_PRACTICE = 5

# Mastery thresholds
MASTERY_STRONG = 0.70
MASTERY_WEAK = 0.50

TEACHER_KEY = os.getenv("TEACHER_KEY", "ThinkTrack2026")  # needed to create a teacher account
LLM_MODEL = os.getenv("THINKTRACK_MODEL", "claude-sonnet-5-5")

HINT_LABELS = {
    1: "Level 1 · Conceptual hint",
    2: "Level 2 · Guided hint",
    3: "Level 3 · Step-by-step guidance",
    4: "Level 4 · Explanation and feedback",
}
