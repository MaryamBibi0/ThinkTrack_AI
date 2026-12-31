"""Diagnosis engine: answer-key check + reasoning rubric + confidence analysis."""
import re
from dataclasses import dataclass, field

from config import CONF_HIGH, CONF_LOW, REASON_GOOD, REASON_PARTIAL

DIAGNOSIS_LABELS = {
    "secure_understanding": "Correct, well explained, confident enough",
    "underconfident": "Correct and well explained, but low confidence",
    "fragile_correct": "Correct answer, but reasoning is weak or missing",
    "confident_misconception": "Wrong answer held with high confidence",
    "partial_understanding": "Wrong answer, but reasoning shows some correct ideas",
    "knowledge_gap": "Wrong answer, low confidence and weak reasoning",
}


@dataclass
class ReasoningResult:
    score: float = 0.0
    level: str = "weak"  # good | partial | weak
    covered: list = field(default_factory=list)
    missing: list = field(default_factory=list)


def _norm(text):
    return re.sub(r"\s+", " ", (text or "").lower()).strip()


def score_reasoning(text, question):
    """Rubric score = share of key concepts mentioned in the explanation.

    This is a transparent keyword rubric. A teacher can review and override
    any score in the dashboard (teacher-reviewed reasoning rubric).
    """
    concepts = question.get("key_concepts", [])
    t = _norm(text)
    if not concepts:
        return ReasoningResult()
    if len(t.split()) < 4:  # too short to count as an explanation
        return ReasoningResult(0.0, "weak", [], [c["id"] for c in concepts])
    covered = [c["id"] for c in concepts if any(k in t for k in c["keywords"])]
    missing = [c["id"] for c in concepts if c["id"] not in covered]
    score = len(covered) / len(concepts)
    level = "good" if score >= REASON_GOOD else "partial" if score >= REASON_PARTIAL else "weak"
    return ReasoningResult(round(score, 2), level, covered, missing)


def confidence_band(conf):
    if conf is None:
        return "medium"
    return "low" if conf < CONF_LOW else "high" if conf >= CONF_HIGH else "medium"


def diagnose(is_correct, reasoning_level, conf):
    band = confidence_band(conf)
    if is_correct:
        if reasoning_level == "good":
            return "underconfident" if band == "low" else "secure_understanding"
        return "fragile_correct"
    if band == "high":
        return "confident_misconception"
    if reasoning_level in ("good", "partial"):
        return "partial_understanding"
    return "knowledge_gap"
