"""SQLite database: schema, helpers and seeding of topics, concepts and questions."""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime

import pandas as pd

from config import DATA_DIR, DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS students(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE,
    is_demo INTEGER DEFAULT 0,
    created_at TEXT,
    last_login TEXT
);
CREATE TABLE IF NOT EXISTS teachers(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    salt TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS topics(
    id TEXT PRIMARY KEY, name TEXT, subject TEXT, grade INTEGER, description TEXT, icon TEXT
);
CREATE TABLE IF NOT EXISTS concepts(
    id TEXT PRIMARY KEY, topic_id TEXT, name TEXT, description TEXT, outcome TEXT, sort_order INTEGER
);
CREATE TABLE IF NOT EXISTS questions(
    id TEXT PRIMARY KEY,
    topic_id TEXT, concept_id TEXT, kind TEXT, difficulty INTEGER,
    text TEXT, options TEXT, correct TEXT, explanation TEXT, outcome TEXT, context TEXT,
    hints TEXT, key_concepts TEXT, distractor_notes TEXT, twin_id TEXT
);
CREATE TABLE IF NOT EXISTS diagnostic_assessments(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER, topic_id TEXT, kind TEXT,
    started_at TEXT, completed_at TEXT, score INTEGER, total INTEGER
);
CREATE TABLE IF NOT EXISTS student_responses(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER, question_id TEXT, context TEXT,
    assessment_id INTEGER, practice_attempt_id INTEGER, attempt_no INTEGER,
    selected TEXT, is_correct INTEGER, confidence INTEGER, reasoning TEXT,
    time_taken REAL, created_at TEXT
);
CREATE TABLE IF NOT EXISTS hint_requests(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER, question_id TEXT, practice_attempt_id INTEGER,
    level INTEGER, trigger TEXT, attempt_no INTEGER, created_at TEXT
);
CREATE TABLE IF NOT EXISTS practice_attempts(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER, question_id TEXT, concept_id TEXT, topic_id TEXT, kind TEXT,
    started_at TEXT, finished_at TEXT,
    attempts INTEGER DEFAULT 0,
    max_hint_level INTEGER DEFAULT 0,
    requested_level INTEGER DEFAULT 0,
    requested_hints INTEGER DEFAULT 0,
    early_requests INTEGER DEFAULT 0,
    first_try_correct INTEGER DEFAULT 0,
    solved INTEGER DEFAULT 0,
    revealed INTEGER DEFAULT 0,
    independent INTEGER DEFAULT 1,
    after_support INTEGER DEFAULT 0,
    reasoning TEXT, reasoning_score REAL,
    outcome REAL, time_total REAL,
    finished INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS learning_progress(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER, topic_id TEXT, event TEXT, score REAL, detail TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS mastery_scores(
    student_id INTEGER, concept_id TEXT, mastery REAL, n INTEGER DEFAULT 0, updated_at TEXT,
    PRIMARY KEY(student_id, concept_id)
);
CREATE TABLE IF NOT EXISTS ai_interactions(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER, question_id TEXT, kind TEXT,
    request_text TEXT, response_text TEXT, source TEXT, created_at TEXT
);
"""


def now():
    return datetime.now().isoformat(timespec="seconds")


@contextmanager
def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def query(sql, params=()):
    with connect() as c:
        return [dict(r) for r in c.execute(sql, params).fetchall()]


def one(sql, params=()):
    rows = query(sql, params)
    return rows[0] if rows else None


def execute(sql, params=()):
    with connect() as c:
        return c.execute(sql, params).lastrowid


def df(sql, params=()):
    with connect() as c:
        return pd.read_sql_query(sql, c, params=params)


def seed_content():
    """Load topics, concepts and questions from the JSON question bank (safe to run on every start)."""
    with open(DATA_DIR / "question_bank.json", encoding="utf-8") as f:
        bank = json.load(f)
    outcomes = {}
    with connect() as c:
        for t in bank["topics"]:
            c.execute("INSERT OR REPLACE INTO topics VALUES(?,?,?,?,?,?)",
                      (t["id"], t["name"], t["subject"], t["grade"], t["description"], t["icon"]))
            for i, cn in enumerate(t["concepts"]):
                outcomes[cn["id"]] = cn["outcome"]
                c.execute("INSERT OR REPLACE INTO concepts VALUES(?,?,?,?,?,?)",
                          (cn["id"], t["id"], cn["name"], cn["description"], cn["outcome"], i))
        for q in bank["questions"]:
            c.execute(
                "INSERT OR REPLACE INTO questions VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (q["id"], q["topic_id"], q["concept_id"], q["kind"], q["difficulty"], q["question"],
                 json.dumps(q["options"]), q["answer"], q["explanation"], outcomes.get(q["concept_id"], ""),
                 q.get("context", ""), json.dumps(q.get("hints", {})), json.dumps(q.get("key_concepts", [])),
                 json.dumps(q.get("distractor_notes", {})), q.get("twin_id")))


def init_db():
    with connect() as c:
        c.executescript(SCHEMA)
    seed_content()
