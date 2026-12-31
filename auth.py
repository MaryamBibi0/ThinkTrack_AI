"""Login for students (name or email, no password) and teachers (email + password)."""
import hashlib
import hmac
import os
import re

import database as db
from config import TEACHER_KEY

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# ------------------------------------------------------------------ students
def login_student(name, email):
    """Log in or register a student using a name and/or an email.

    Returns (student_dict, message) or (None, error_message).
    Students have no password: this is meant for a classroom prototype.
    """
    name = " ".join((name or "").split())
    email = (email or "").strip().lower()
    if not name and not email:
        return None, "Please type your name or your email."
    if email and not EMAIL_RE.match(email):
        return None, "That email does not look right. Please check it."

    if email:
        row = db.one("SELECT * FROM students WHERE email=?", (email,))
        if row is None:
            row_id = db.execute(
                "INSERT INTO students(name, email, created_at, last_login) VALUES(?,?,?,?)",
                (name or email.split("@")[0], email, db.now(), db.now()))
            return db.one("SELECT * FROM students WHERE id=?", (row_id,)), "Welcome to ThinkTrack AI! 🎉"
    else:
        rows = db.query("SELECT * FROM students WHERE lower(name)=lower(?) AND email IS NULL", (name,))
        any_same_name = db.query("SELECT id FROM students WHERE lower(name)=lower(?)", (name,))
        if len(any_same_name) > 1:
            return None, "More than one student has this name. Please log in with your email."
        row = rows[0] if rows else None
        if row is None and any_same_name:
            return None, "This name is saved with an email. Please type your email too."
        if row is None:
            row_id = db.execute("INSERT INTO students(name, created_at, last_login) VALUES(?,?,?)",
                                (name, db.now(), db.now()))
            return db.one("SELECT * FROM students WHERE id=?", (row_id,)), "Welcome to ThinkTrack AI! 🎉"

    db.execute("UPDATE students SET last_login=? WHERE id=?", (db.now(), row["id"]))
    return db.one("SELECT * FROM students WHERE id=?", (row["id"],)), f"Welcome back, {row['name']}! 👋"


# ------------------------------------------------------------------ teachers
def _hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 120_000).hex()


def register_teacher(name, email, password, key):
    name = " ".join((name or "").split())
    email = (email or "").strip().lower()
    if not name or not EMAIL_RE.match(email):
        return None, "Please enter your name and a valid email."
    if len(password or "") < 6:
        return None, "Password must be at least 6 characters."
    if key != TEACHER_KEY:
        return None, "Wrong teacher registration key. Ask your school administrator."
    if db.one("SELECT id FROM teachers WHERE email=?", (email,)):
        return None, "A teacher with this email already exists. Please log in."
    salt = os.urandom(16).hex()
    tid = db.execute("INSERT INTO teachers(name,email,salt,password_hash,created_at) VALUES(?,?,?,?,?)",
                     (name, email, salt, _hash(password, salt), db.now()))
    return db.one("SELECT id, name, email FROM teachers WHERE id=?", (tid,)), "Teacher account created."


def login_teacher(email, password):
    email = (email or "").strip().lower()
    row = db.one("SELECT * FROM teachers WHERE email=?", (email,))
    if not row or not hmac.compare_digest(row["password_hash"], _hash(password or "", row["salt"])):
        return None, "Wrong email or password."
    return {"id": row["id"], "name": row["name"], "email": row["email"]}, f"Welcome, {row['name']}!"
