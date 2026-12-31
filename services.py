"""Business logic (no UI code): Student Attempt -> Response Analysis -> Adaptive Hint ->
Student Reflection -> Independent Practice -> Performance Tracking."""
import json
import random

import adaptive
import database as db
import diagnosis as dg
import independence
import llm_support
from config import (CONFIDENCE_CHOICES, HINT_LABELS, MASTERY_STRONG, MASTERY_WEAK,
                    MAX_ATTEMPTS_PRACTICE, MAX_ATTEMPTS_SIMILAR)

ASSESS_KIND_TO_Q = {"pre": "diagnostic", "post": "post", "challenge": "challenge"}


# ------------------------------------------------------------------ questions
def get_question(qid):
    """Full question (backend only, includes the correct answer)."""
    r = db.one("SELECT * FROM questions WHERE id=?", (qid,))
    if not r:
        return None
    for k in ("options", "hints", "distractor_notes"):
        r[k] = json.loads(r[k] or "{}")
    r["key_concepts"] = json.loads(r["key_concepts"] or "[]")
    return r


def public_question(qid):
    """Question for the screen: the correct answer, hints and explanation are NOT sent to the UI."""
    q = get_question(qid)
    return {k: q[k] for k in ("id", "kind", "concept_id", "difficulty", "text", "options", "context", "outcome")}


def shuffled_options(student_id, q):
    items = list(q["options"].items())
    random.Random(f"{student_id}-{q['id']}").shuffle(items)
    return items


def reveal(qid):
    """Correct answer + explanation. Call only after the student has finished the question."""
    q = get_question(qid)
    return {"correct": q["correct"], "correct_text": q["options"][q["correct"]], "explanation": q["explanation"]}


# ------------------------------------------------------------------ mastery & progress
def get_mastery(student_id, concept_id=None):
    if concept_id:
        r = db.one("SELECT mastery FROM mastery_scores WHERE student_id=? AND concept_id=?", (student_id, concept_id))
        return r["mastery"] if r else 0.5
    return {r["concept_id"]: r["mastery"] for r in
            db.query("SELECT concept_id, mastery FROM mastery_scores WHERE student_id=?", (student_id,))}


def update_mastery(student_id, concept_id, outcome, weight):
    old = db.one("SELECT mastery, n FROM mastery_scores WHERE student_id=? AND concept_id=?", (student_id, concept_id))
    prior, n = (old["mastery"], old["n"]) if old else (0.5, 0)
    new = (1 - weight) * prior + weight * outcome
    db.execute("INSERT OR REPLACE INTO mastery_scores VALUES(?,?,?,?,?)", (student_id, concept_id, new, n + 1, db.now()))
    return prior, new


def log_progress(student_id, topic_id, event, score, detail=None):
    db.execute("INSERT INTO learning_progress(student_id, topic_id, event, score, detail, created_at) VALUES(?,?,?,?,?,?)",
               (student_id, topic_id, event, score, json.dumps(detail or {}), db.now()))


def log_ai(student_id, qid, kind, request, response, source):
    db.execute("INSERT INTO ai_interactions(student_id, question_id, kind, request_text, response_text, source, created_at) "
               "VALUES(?,?,?,?,?,?,?)", (student_id, qid, kind, request, response, source, db.now()))


def _save_response(student_id, qid, context, selected, correct, confidence, reasoning="", time_taken=0.0,
                   assessment_id=None, attempt_id=None, attempt_no=1):
    db.execute(
        "INSERT INTO student_responses(student_id, question_id, context, assessment_id, practice_attempt_id, attempt_no, "
        "selected, is_correct, confidence, reasoning, time_taken, created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        (student_id, qid, context, assessment_id, attempt_id, attempt_no, selected, int(correct), confidence,
         reasoning, time_taken, db.now()))


# ------------------------------------------------------------------ assessments (diagnostic / post / challenge)
def latest_assessment(student_id, topic_id, kind, completed=True):
    sql = "SELECT * FROM diagnostic_assessments WHERE student_id=? AND topic_id=? AND kind=?"
    if completed:
        sql += " AND completed_at IS NOT NULL"
    return db.one(sql + " ORDER BY id DESC LIMIT 1", (student_id, topic_id, kind))


def start_assessment(student_id, topic_id, kind):
    row = latest_assessment(student_id, topic_id, kind, completed=False)
    if row is None:
        aid = db.execute("INSERT INTO diagnostic_assessments(student_id, topic_id, kind, started_at) VALUES(?,?,?,?)",
                         (student_id, topic_id, kind, db.now()))
    else:
        aid = row["id"]
    qids = [r["id"] for r in db.query(
        "SELECT q.id FROM questions q JOIN concepts c ON c.id=q.concept_id "
        "WHERE q.topic_id=? AND q.kind=? ORDER BY c.sort_order, q.id", (topic_id, ASSESS_KIND_TO_Q[kind]))]
    answered = {r["question_id"] for r in db.query(
        "SELECT question_id FROM student_responses WHERE assessment_id=?", (aid,))}
    return {"id": aid, "qids": qids, "answered": answered}


def submit_assessment_answer(assessment_id, student_id, qid, selected, confidence, reasoning="", time_taken=0.0):
    q = get_question(qid)
    correct = selected == q["correct"]
    kind = db.one("SELECT kind FROM diagnostic_assessments WHERE id=?", (assessment_id,))["kind"]
    _save_response(student_id, qid, kind, selected, correct, confidence, reasoning, time_taken, assessment_id=assessment_id)
    return {"is_correct": correct}  # the answer itself is never returned


def assessment_summary(assessment_id):
    a = db.one("SELECT * FROM diagnostic_assessments WHERE id=?", (assessment_id,))
    rows = db.query(
        "SELECT r.*, q.concept_id, q.text, q.explanation, c.name AS concept_name, c.sort_order "
        "FROM student_responses r JOIN questions q ON q.id=r.question_id JOIN concepts c ON c.id=q.concept_id "
        "WHERE r.assessment_id=? ORDER BY c.sort_order, r.id", (assessment_id,))
    concepts = {}
    for r in rows:
        c = concepts.setdefault(r["concept_id"], {"id": r["concept_id"], "name": r["concept_name"], "score": 0, "total": 0})
        c["score"] += r["is_correct"]
        c["total"] += 1
    for c in concepts.values():
        c["pct"] = c["score"] / c["total"]
        c["status"] = "strong" if c["pct"] >= MASTERY_STRONG else "needs improvement"
    score = sum(r["is_correct"] for r in rows)
    return {"assessment": a, "score": score, "total": len(rows), "pct": score / len(rows) if rows else 0,
            "concepts": list(concepts.values()), "rows": rows}


def complete_assessment(assessment_id):
    summary = assessment_summary(assessment_id)
    a = summary["assessment"]
    weight = 0.3 if a["kind"] == "challenge" else 0.6
    for c in summary["concepts"]:
        update_mastery(a["student_id"], c["id"], c["pct"], weight)
    db.execute("UPDATE diagnostic_assessments SET completed_at=?, score=?, total=? WHERE id=?",
               (db.now(), summary["score"], summary["total"], assessment_id))
    log_progress(a["student_id"], a["topic_id"], {"pre": "diagnostic", "post": "post", "challenge": "challenge"}[a["kind"]],
                 round(100 * summary["pct"], 1), {"concepts": {c["id"]: c["pct"] for c in summary["concepts"]}})
    return summary


# ------------------------------------------------------------------ practice
def _attempt(attempt_id):
    return db.one("SELECT * FROM practice_attempts WHERE id=?", (attempt_id,))


def begin_practice(student_id, qid, kind):
    row = db.one("SELECT id FROM practice_attempts WHERE student_id=? AND question_id=? AND finished=0", (student_id, qid))
    if row:
        return row["id"]
    q = get_question(qid)
    return db.execute(
        "INSERT INTO practice_attempts(student_id, question_id, concept_id, topic_id, kind, started_at, after_support) "
        "VALUES(?,?,?,?,?,?,?)",
        (student_id, qid, q["concept_id"], q["topic_id"], kind, db.now(), 1 if kind == "similar" else 0))


def _deliver_hint(a, q, level, selected, trigger, confident_error=False):
    text, source = llm_support.hint(level, q, selected, confident_error=confident_error)
    db.execute("INSERT INTO hint_requests(student_id, question_id, practice_attempt_id, level, trigger, attempt_no, created_at) "
               "VALUES(?,?,?,?,?,?,?)", (a["student_id"], q["id"], a["id"], level, trigger, a["attempts"], db.now()))
    log_ai(a["student_id"], q["id"], f"hint_l{level}", f"{trigger} hint, attempt {a['attempts']}", text, source)
    requested = 1 if trigger == "student" else 0
    db.execute("UPDATE practice_attempts SET max_hint_level=MAX(max_hint_level,?), "
               "requested_level=MAX(requested_level,?), requested_hints=requested_hints+?, independent=0, "
               "revealed=CASE WHEN ?=4 THEN 1 ELSE revealed END WHERE id=?",
               (level, level if requested else 0, requested, level, a["id"]))
    return {"level": level, "label": HINT_LABELS[level], "text": text, "source": source, "trigger": trigger}


def submit_practice_answer(attempt_id, selected, confidence, time_taken=0.0):
    """Check an MCQ answer. Tells the student if it is correct and, if not, gives an adaptive hint."""
    a = _attempt(attempt_id)
    q = get_question(a["question_id"])
    max_attempts = MAX_ATTEMPTS_SIMILAR if a["kind"] == "similar" else MAX_ATTEMPTS_PRACTICE
    n = a["attempts"] + 1
    correct = selected == q["correct"]
    _save_response(a["student_id"], q["id"], a["kind"], selected, correct, confidence, "", time_taken,
                   attempt_id=attempt_id, attempt_no=n)
    db.execute("UPDATE practice_attempts SET attempts=?, first_try_correct=CASE WHEN ?=1 THEN ? ELSE first_try_correct END, "
               "solved=? WHERE id=?", (n, n, int(correct), int(correct) if correct else a["solved"], attempt_id))
    a = _attempt(attempt_id)
    band = dg.confidence_band(confidence)
    result = {"is_correct": correct, "attempt_no": n, "max_attempts": max_attempts, "final": False,
              "hint": None, "confident_error": (not correct and band == "high")}
    if correct:
        result["final"] = a["kind"] == "similar"
        return result
    if n >= max_attempts:
        result["final"] = True
        result["hint"] = _deliver_hint(a, q, 4, selected, "auto")
        return result
    if a["kind"] == "practice":
        level = adaptive.recommended_level(n, a["max_hint_level"], band, get_mastery(a["student_id"], q["concept_id"]))
        result["hint"] = _deliver_hint(a, q, level, selected, "auto", confident_error=result["confident_error"])
    return result


def last_selected(attempt_id):
    r = db.one("SELECT selected FROM student_responses WHERE practice_attempt_id=? ORDER BY id DESC LIMIT 1", (attempt_id,))
    return r["selected"] if r else None


def request_hint(attempt_id):
    """The student asks for more help. Hints are locked until the student has tried at least once."""
    a = _attempt(attempt_id)
    if a["kind"] != "practice":
        return {"ok": False, "msg": "Hints are switched off for this question. You can do it on your own! 💪"}
    if a["solved"] or a["revealed"] or a["finished"]:
        return {"ok": False, "msg": "This question is finished."}
    if a["attempts"] == 0:
        db.execute("INSERT INTO hint_requests(student_id, question_id, practice_attempt_id, level, trigger, attempt_no, created_at) "
                   "VALUES(?,?,?,?,?,?,?)", (a["student_id"], a["question_id"], attempt_id, 0, "early", 0, db.now()))
        db.execute("UPDATE practice_attempts SET early_requests=early_requests+1 WHERE id=?", (attempt_id,))
        return {"ok": False, "early": True,
                "msg": "Try first! 🌟 Choose the answer you think is best. I will help you right after."}
    if a["max_hint_level"] >= 3:
        return {"ok": False, "msg": "You have seen all the clues. Try again, or tap 'Explain it to me'."}
    q = get_question(a["question_id"])
    h = _deliver_hint(a, q, a["max_hint_level"] + 1, last_selected(attempt_id), "student")
    return {"ok": True, **h}


def explain_it(attempt_id):
    """Level 4: full explanation. Allowed only after real effort (2 attempts or all clues seen)."""
    a = _attempt(attempt_id)
    if a["attempts"] < 2 and a["max_hint_level"] < 3:
        return {"ok": False, "msg": "Try the question again first, then I will explain it. 😊"}
    q = get_question(a["question_id"])
    h = _deliver_hint(a, q, 4, last_selected(attempt_id), "student")
    return {"ok": True, **h}


def submit_reflection(attempt_id, text):
    """Student explains the answer in their own words; the rubric checks it and a follow-up question may be asked."""
    a = _attempt(attempt_id)
    q = get_question(a["question_id"])
    rr = dg.score_reasoning(text, q)
    db.execute("UPDATE practice_attempts SET reasoning=?, reasoning_score=? WHERE id=?", (text, rr.score, attempt_id))
    feedback, source = llm_support.reflection_feedback(q, text, rr)
    log_ai(a["student_id"], q["id"], "reflection_feedback", text, feedback, source)
    return {"level": rr.level, "score": rr.score, "text": feedback}


def ask_coach(student_id, text, attempt_id=None):
    q, active = None, False
    if attempt_id:
        a = _attempt(attempt_id)
        q = get_question(a["question_id"])
        active = not (a["solved"] or a["revealed"] or a["finished"])
    answer, source = llm_support.coach_chat(text, q, active)
    log_ai(student_id, q["id"] if q else None, "coach_chat", text, answer, source)
    return {"text": answer, "source": source}


def finish_practice(attempt_id):
    a = _attempt(attempt_id)
    q = get_question(a["question_id"])
    time_total = (db.one("SELECT COALESCE(SUM(time_taken),0) t FROM student_responses WHERE practice_attempt_id=?",
                         (attempt_id,)) or {"t": 0})["t"]
    outcome = adaptive.outcome_score(a["kind"], a["solved"], a["attempts"], a["first_try_correct"], a["max_hint_level"])
    if not a["finished"]:
        db.execute("UPDATE practice_attempts SET finished=1, finished_at=?, outcome=?, time_total=? WHERE id=?",
                   (db.now(), outcome, time_total, attempt_id))
        before, after = update_mastery(a["student_id"], q["concept_id"], outcome, 0.4)
        log_progress(a["student_id"], a["topic_id"], "practice", round(outcome, 2),
                     {"qid": q["id"], "kind": a["kind"], "attempts": a["attempts"], "hint": a["max_hint_level"]})
    else:
        before = after = get_mastery(a["student_id"], q["concept_id"])
    return {"outcome": outcome, "stars": adaptive.stars_for(outcome), "mastery_before": before, "mastery_after": after,
            "recommendation": next_recommendation(a["student_id"], a["topic_id"])}


def next_recommendation(student_id, topic_id):
    """The adaptive decision: what should this student do next?"""
    last = db.one("SELECT * FROM practice_attempts WHERE student_id=? AND topic_id=? AND finished=1 "
                  "ORDER BY id DESC LIMIT 1", (student_id, topic_id))
    mastery = get_mastery(student_id)
    m_last = mastery.get(last["concept_id"], 0.5) if last else 0.5
    action, message = adaptive.next_step(last, m_last)

    done_ids = {r["question_id"] for r in db.query(
        "SELECT question_id FROM practice_attempts WHERE student_id=? AND finished=1", (student_id,))}
    # similar (twin) question after guidance
    if action == "similar" and last:
        twin = db.one("SELECT twin_id FROM questions WHERE id=?", (last["question_id"],))["twin_id"]
        if twin and twin not in done_ids:
            return {"action": "similar", "message": message, "qid": twin, "kind": "similar", "concept_id": last["concept_id"]}
        action, message = "continue", "Nice work! Here is the next question."
    candidates = [q for q in db.query("SELECT id, concept_id, difficulty FROM questions WHERE topic_id=? AND kind='practice'",
                                      (topic_id,)) if q["id"] not in done_ids]
    q = adaptive.pick_question(candidates, mastery, action)
    if q is None:
        return {"action": "complete", "message": "You finished all the practice questions! 🎉", "qid": None, "kind": None,
                "concept_id": None}
    return {"action": action, "message": message, "qid": q["id"], "kind": "practice", "concept_id": q["concept_id"]}


# ------------------------------------------------------------------ overview numbers
def practice_counts(student_id, topic_id):
    r = db.one("SELECT COUNT(*) n, COALESCE(SUM(outcome),0) o FROM practice_attempts "
               "WHERE student_id=? AND topic_id=? AND kind='practice' AND finished=1", (student_id, topic_id))
    total = db.one("SELECT COUNT(*) n FROM questions WHERE topic_id=? AND kind='practice'", (topic_id,))["n"]
    stars = db.one("SELECT COALESCE(SUM(ROUND(outcome*3)),0) s FROM practice_attempts WHERE student_id=? AND finished=1",
                   (student_id,))["s"]
    return {"done": r["n"], "total": total, "stars": int(stars)}


def student_offloading(student_id):
    attempts = db.query("SELECT * FROM practice_attempts WHERE student_id=?", (student_id,))
    return independence.offloading_score(attempts)
