"""Create SAMPLE students so you can demonstrate the teacher dashboard.

The data is random. It is marked as demo data in the dashboard and must NEVER be presented as
real student results. Run:  python seed_demo.py [number_of_students]
"""
import math
import random
import sys

import database as db
import services as svc
from config import CONFIDENCE_CHOICES, DEFAULT_TOPIC

NAMES = ["Ayesha Khan", "Bilal Ahmed", "Fatima Noor", "Hamza Ali", "Sana Malik", "Usman Tariq", "Hira Aslam",
         "Zain Abbas", "Maryam Iqbal", "Ali Raza", "Noor Fatima", "Ahmad Hassan"]
CONFS = list(CONFIDENCE_CHOICES.values())


def _p(theta, q, bonus=0.0):
    return 1 / (1 + math.exp(-(3.2 * (theta + bonus - 0.5) - 0.6 * (q["difficulty"] - 2))))


def _wrong(q, rng):
    return rng.choice([k for k in q["options"] if k != q["correct"]])


def _assess(sid, kind, theta, bonus, rng, over):
    info = svc.start_assessment(sid, DEFAULT_TOPIC, kind)
    for qid in info["qids"]:
        q = svc.get_question(qid)
        ok = rng.random() < _p(theta, q, bonus)
        conf = rng.choice(CONFS[2:] if (ok or rng.random() < over) else CONFS[:3])
        words = " ".join(rng.choice(k["keywords"]) for k in q["key_concepts"] if rng.random() < theta) or "not sure"
        svc.submit_assessment_answer(info["id"], sid, qid, q["correct"] if ok else _wrong(q, rng), conf,
                                     words if kind == "challenge" else "", rng.uniform(15, 60))
    svc.complete_assessment(info["id"])


def _practice(sid, theta, helpseek, rng, n):
    for _ in range(n):
        rec = svc.next_recommendation(sid, DEFAULT_TOPIC)
        if rec["qid"] is None:
            break
        aid = svc.begin_practice(sid, rec["qid"], rec["kind"])
        q = svc.get_question(rec["qid"])
        if rec["kind"] == "practice" and rng.random() < helpseek * 0.4:
            svc.request_hint(aid)  # early request (blocked)
        bonus, last_ok = 0.0, False
        for _try in range(3):
            ok = rng.random() < _p(theta, q, bonus)
            r = svc.submit_practice_answer(aid, q["correct"] if ok else _wrong(q, rng),
                                           rng.choice(CONFS), rng.uniform(10, 50))
            last_ok = ok
            if ok or r["final"]:
                break
            bonus += 0.2
            if rec["kind"] == "practice" and rng.random() < helpseek:
                svc.request_hint(aid)
                bonus += 0.1
        if last_ok and rec["kind"] == "practice" and rng.random() < 0.7:
            words = " ".join(rng.choice(k["keywords"]) for k in q["key_concepts"] if rng.random() < theta)
            svc.submit_reflection(aid, f"I think so because {words or 'it is right'}")
        svc.finish_practice(aid)


def run(n=8, seed=11):
    rng = random.Random(seed)
    db.init_db()
    for s in db.query("SELECT id FROM students WHERE is_demo=1"):
        for t in ("student_responses", "hint_requests", "practice_attempts", "learning_progress", "mastery_scores",
                  "ai_interactions", "diagnostic_assessments"):
            db.execute(f"DELETE FROM {t} WHERE student_id=?", (s["id"],))
        db.execute("DELETE FROM students WHERE id=?", (s["id"],))
    for i in range(n):
        name = NAMES[i % len(NAMES)] + (f" {i // len(NAMES) + 1}" if i >= len(NAMES) else "")
        email = f"demo{i + 1:02d}@example.com"
        sid = db.execute("INSERT INTO students(name, email, is_demo, created_at, last_login) VALUES(?,?,?,?,?)",
                         (name, email, 1, db.now(), db.now()))
        theta = min(0.9, max(0.15, rng.gauss(0.5, 0.17)))
        helpseek = min(0.95, max(0.05, rng.gauss(0.5, 0.3)))
        _assess(sid, "pre", theta, 0.0, rng, over=0.3)
        _practice(sid, theta, helpseek, rng, 14)
        _assess(sid, "post", theta, 0.1, rng, over=0.3)
        _assess(sid, "challenge", theta, 0.05, rng, over=0.3)
    return n


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    print(f"Created {run(n)} sample students (is_demo=1).")
