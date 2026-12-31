"""Reports computed from real student activity stored in the database."""
import json

import pandas as pd

import database as db
import independence
from config import MASTERY_STRONG, MASTERY_WEAK


def _pct(v):
    return None if v is None else round(100 * v, 1)


def _assessment_pct(student_id, kind):
    r = db.one("SELECT score, total FROM diagnostic_assessments WHERE student_id=? AND kind=? AND completed_at IS NOT NULL "
               "ORDER BY id DESC LIMIT 1", (student_id, kind))
    return _pct(r["score"] / r["total"]) if r and r["total"] else None


def student_row(s, topic_id, concept_names):
    attempts = db.query("SELECT * FROM practice_attempts WHERE student_id=?", (s["id"],))
    practice = [a for a in attempts if a["kind"] == "practice" and a["finished"]]
    off = independence.offloading_score(attempts)
    mastery = {r["concept_id"]: r["mastery"] for r in
               db.query("SELECT concept_id, mastery FROM mastery_scores WHERE student_id=?", (s["id"],))}
    avg_mastery = sum(mastery.values()) / len(mastery) if mastery else None
    weak = [concept_names.get(c, c) for c, m in mastery.items() if m < MASTERY_WEAK]
    pre, post = _assessment_pct(s["id"], "pre"), _assessment_pct(s["id"], "post")
    challenge = _assessment_pct(s["id"], "challenge")
    reasons = []
    if avg_mastery is not None and avg_mastery < MASTERY_WEAK:
        reasons.append("low mastery")
    if off and off["score"] >= 66:
        reasons.append("high hint reliance")
    if len(weak) >= 3:
        reasons.append(f"{len(weak)} weak concepts")
    last = db.one("SELECT MAX(created_at) t FROM student_responses WHERE student_id=?", (s["id"],))["t"]
    return {
        "id": s["id"], "name": s["name"], "email": s["email"] or "-", "demo": bool(s["is_demo"]),
        "diagnostic_%": pre, "post_%": post, "gain": None if pre is None or post is None else round(post - pre, 1),
        "challenge_%": challenge,
        "practice_done": len(practice),
        "first_try_%": _pct(sum(a["first_try_correct"] for a in practice) / len(practice)) if practice else None,
        "hints_requested": sum(a["requested_hints"] for a in attempts),
        "early_hint_requests": sum(a["early_requests"] for a in attempts),
        "avg_attempts": round(sum(a["attempts"] for a in practice) / len(practice), 2) if practice else None,
        "offloading_score": off["score"] if off else None,
        "independence": off["label"] if off else "Not enough data",
        "avg_mastery_%": _pct(avg_mastery), "weak_concepts": ", ".join(weak) if weak else "-",
        "needs_support": bool(reasons), "support_reason": ", ".join(reasons) or "-",
        "last_active": last or "-",
    }


def students_summary(topic_id, include_demo=True):
    names = {c["id"]: c["name"] for c in db.query("SELECT id, name FROM concepts WHERE topic_id=?", (topic_id,))}
    students = db.query("SELECT * FROM students ORDER BY name")
    if not include_demo:
        students = [s for s in students if not s["is_demo"]]
    return pd.DataFrame([student_row(s, topic_id, names) for s in students])


def mastery_matrix(topic_id, include_demo=True):
    """Rows = students, columns = concepts (mastery 0-1)."""
    d = db.df("SELECT s.name, s.is_demo, c.name AS concept, c.sort_order, m.mastery FROM mastery_scores m "
              "JOIN students s ON s.id=m.student_id JOIN concepts c ON c.id=m.concept_id WHERE c.topic_id=?", (topic_id,))
    if d.empty:
        return pd.DataFrame()
    if not include_demo:
        d = d[d["is_demo"] == 0]
    if d.empty:
        return pd.DataFrame()
    order = d.drop_duplicates("concept").sort_values("sort_order")["concept"].tolist()
    return d.pivot_table(index="name", columns="concept", values="mastery")[order]


def student_mastery(student_id, topic_id):
    return db.df("SELECT c.name AS concept, c.sort_order, COALESCE(m.mastery, NULL) AS mastery FROM concepts c "
                 "LEFT JOIN mastery_scores m ON m.concept_id=c.id AND m.student_id=? WHERE c.topic_id=? "
                 "ORDER BY c.sort_order", (student_id, topic_id, ))


def student_timeline(student_id):
    d = db.df("SELECT event, score, created_at FROM learning_progress WHERE student_id=? ORDER BY id", (student_id,))
    if not d.empty:
        d["step"] = range(1, len(d) + 1)
    return d


def hint_level_counts(student_id):
    return db.df("SELECT level, trigger, COUNT(*) AS n FROM hint_requests WHERE student_id=? AND level>0 "
                 "GROUP BY level, trigger", (student_id,))


def response_history(student_id):
    return db.df("SELECT r.created_at, r.context, r.question_id, q.text AS question, r.attempt_no, r.selected, "
                 "r.is_correct, r.confidence, r.time_taken FROM student_responses r JOIN questions q ON q.id=r.question_id "
                 "WHERE r.student_id=? ORDER BY r.id", (student_id,))


def ai_history(student_id):
    return db.df("SELECT created_at, question_id, kind, request_text, response_text, source FROM ai_interactions "
                 "WHERE student_id=? ORDER BY id DESC", (student_id,))


def attempts_history(student_id):
    return db.df("SELECT question_id, kind, attempts, max_hint_level, requested_hints, early_requests, first_try_correct, "
                 "solved, revealed, reasoning, outcome, time_total FROM practice_attempts WHERE student_id=? AND finished=1 "
                 "ORDER BY id", (student_id,))


def class_prepost(topic_id, include_demo=True):
    d = students_summary(topic_id, include_demo)
    return d[["name", "diagnostic_%", "post_%"]].dropna() if not d.empty else d
