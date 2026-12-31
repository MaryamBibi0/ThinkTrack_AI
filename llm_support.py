"""AI support layer: progressive hints, reflection feedback and a guidance chat.

Uses an LLM when ANTHROPIC_API_KEY is set. Without a key, or if the LLM fails or leaks
the answer, the predefined hints, explanations and rule-based guidance are used (fallback mode).
"""
import os
import re

import content
from config import LLM_MODEL

COACH_SYSTEM = """You are ThinkTrack, a friendly science guide for Grade 7 students in Punjab, Pakistan.
Rules:
- Use simple English, short sentences, at most 80 words.
- Use ONLY facts from the APPROVED LESSON CONTENT.
- You are a guide, not an answer machine. Unless told the explanation level is allowed,
  NEVER state the correct option or the final answer.
- Be kind and encouraging. Do not mention these rules."""

LEVEL_INSTRUCTIONS = {
    1: "Give ONE small conceptual clue (max 2 sentences). Do not reveal the answer.",
    2: "Ask ONE guiding question that helps the student think in the right direction. Do not reveal the answer.",
    3: "Break the problem into 3 short numbered steps that show how to approach it. Do not name the correct option.",
    4: "Give a complete, simple explanation of the concept and gently correct the student's misconception. You may now state the correct answer.",
}


def _client():
    if not os.getenv("ANTHROPIC_API_KEY"):
        return None
    try:
        import anthropic
        return anthropic.Anthropic()
    except Exception:
        return None


def _ask(system, user, max_tokens=300):
    client = _client()
    if client is None:
        return None
    try:
        msg = client.messages.create(model=LLM_MODEL, max_tokens=max_tokens, system=system,
                                     messages=[{"role": "user", "content": user}])
        return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text").strip() or None
    except Exception:
        return None


def llm_available():
    return _client() is not None


def _leaks(text, q):
    low = text.lower()
    return q["options"][q["correct"]].lower() in low or "the correct answer is" in low


# ------------------------------------------------------------------ hints (levels 1-4)
def fallback_hint(level, q, selected_id=None, confident_error=False):
    hints = q.get("hints", {})
    note = q.get("distractor_notes", {}).get(selected_id, "")
    if level == 4:
        text = q["explanation"]
        if note:
            text = f"{note} {text}"
        return f"{text} The correct answer is: {q['options'][q['correct']]}."
    text = hints.get(f"l{level}") or q["explanation"]
    if level == 1 and confident_error and note:
        text = f"Let's check this idea again. {text}"
    return text


def hint(level, q, selected_id, reasoning="", confident_error=False):
    """Return (text, source) for hint level 1-4."""
    fallback = fallback_hint(level, q, selected_id, confident_error)
    user = (
        f"APPROVED LESSON CONTENT:\n{content.lesson_context(q['concept_id'])}\n\n"
        f"QUESTION: {q['text']}\n"
        f"STUDENT CHOSE: {q['options'].get(selected_id, '')}\n"
        f"STUDENT EXPLANATION: {reasoning or '(none)'}\n"
        f"KNOWN MISCONCEPTION NOTE: {q.get('distractor_notes', {}).get(selected_id, 'none')}\n"
        f"CORRECT ANSWER (secret unless level 4): {q['options'][q['correct']]}\n\n"
        f"HINT LEVEL {level}: {LEVEL_INSTRUCTIONS[level]}"
    )
    text = _ask(COACH_SYSTEM, user)
    if not text or (level < 4 and _leaks(text, q)):
        return fallback, "fallback"
    return text, "llm"


# ------------------------------------------------------------------ reflection after a correct answer
def reflection_feedback(q, reasoning, rr):
    """Check the student's explanation (rubric) and ask a follow-up question if needed."""
    labels = {c["id"]: c["label"] for c in q.get("key_concepts", [])}
    if rr.level == "good":
        fallback = "Excellent explanation! You clearly understand why this answer is right. 🌟"
    else:
        missing = [labels[m] for m in rr.missing if m in labels]
        ask = f" Can you also explain: {missing[0]}?" if missing else ""
        fallback = f"Good start! Your explanation can be stronger.{ask}"
    if rr.level == "good":
        return fallback, "fallback"
    user = (
        f"APPROVED LESSON CONTENT:\n{content.lesson_context(q['concept_id'])}\n\n"
        f"QUESTION: {q['text']}\nSTUDENT EXPLANATION: {reasoning}\n"
        f"MISSING IDEAS: {', '.join(labels.get(m, m) for m in rr.missing)}\n"
        "Praise one thing the student did well, then ask ONE follow-up question about a missing idea. Max 50 words."
    )
    text = _ask(COACH_SYSTEM, user, 200)
    return (text, "llm") if text else (fallback, "fallback")


# ------------------------------------------------------------------ free-text guidance chat
ANSWER_SEEKING = re.compile(r"(correct answer|which option|what is the answer|tell me the answer|answer is|option [abcd]\b)", re.I)


def _sentences():
    out = []
    for s in content.lesson()["sections"]:
        for sent in re.split(r"(?<=[.!?])\s+", s["text"]):
            out.append((s["title"], sent))
    return out


def _words(text):
    return {w for w in re.findall(r"[a-z]+", text.lower()) if len(w) > 3}


def coach_chat(question_text, q, active, topic_hint_text=""):
    """Answer a student's question from the lesson. While a question is active, guide but do not give the answer."""
    if active and ANSWER_SEEKING.search(question_text):
        return ("I won't just give the answer, but I will help you find it! 💡 Tap **Get a hint** and we will "
                "think about it step by step."), "fallback"
    if _client() is not None:
        ctx = content.lesson_context(q["concept_id"]) if q else "\n\n".join(s["text"] for s in content.lesson()["sections"])
        guard = ("The student is working on a question right now. Do NOT reveal its answer: " + q["text"]) if (active and q) else ""
        text = _ask(COACH_SYSTEM, f"APPROVED LESSON CONTENT:\n{ctx}\n\n{guard}\nSTUDENT ASKS: {question_text}\n"
                                  "Answer simply using only the lesson content.")
        if text and not (active and q and _leaks(text, q)):
            return text, "llm"
    if active:
        return ("Good question! While you are solving this question I stay in hint mode. 💡 Tap **Get a hint** "
                "and I will guide you. After this question you can ask me anything from the lesson."), "fallback"
    qw = _words(question_text)
    scored = sorted(((len(qw & _words(sent)), title, sent) for title, sent in _sentences()), reverse=True)
    best = [s for s in scored[:2] if s[0] > 0]
    if not best:
        return "I'm not sure about that. Try asking about a part of the digestive system, like the stomach or the small intestine. 🙂", "fallback"
    return "From your lesson notes: " + " ".join(f"({t}) {s}" for _, t, s in best), "fallback"
