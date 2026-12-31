"""Lesson notes, topics and concepts."""
import json
from functools import lru_cache

import database as db
from config import DATA_DIR


@lru_cache(maxsize=1)
def lesson():
    with open(DATA_DIR / "lesson_content.json", encoding="utf-8") as f:
        return json.load(f)


def section(concept_id):
    for s in lesson()["sections"]:
        if s["id"] == concept_id:
            return s
    return None


def lesson_context(concept_id):
    """Approved lesson text used to ground the AI (overview + the concept section)."""
    parts = []
    for sid in ("overview", concept_id):
        s = section(sid)
        if s and s["text"] not in parts:
            parts.append(s["text"])
    return "\n\n".join(parts)


def topics():
    return db.query("SELECT * FROM topics ORDER BY name")


def concepts(topic_id):
    return db.query("SELECT * FROM concepts WHERE topic_id=? ORDER BY sort_order", (topic_id,))


def concept_names(topic_id):
    return {c["id"]: c["name"] for c in concepts(topic_id)}
