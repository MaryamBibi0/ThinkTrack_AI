"""Adaptive Decision Engine (rule-based scoring).

It decides (1) which hint level to give after a wrong answer, (2) how a finished question
is scored, and (3) what the student should do next: conceptual/more detailed hint, simpler
question, additional explanation, similar practice question or a more challenging question.
"""
from config import MASTERY_STRONG, MASTERY_WEAK


# ------------------------------------------------------------------ hint level after a wrong attempt
def recommended_level(attempt_no, max_level, conf_band, mastery):
    """Progressive hint strategy: Level 1 -> 2 -> 3 (Level 4 is the final explanation).

    - strong mastery of the concept: move gently (one level at a time)
    - weak mastery and a repeated mistake: skip ahead one level
    - a confident wrong answer starts with a conceptual hint that challenges the idea
    """
    level = max_level + 1
    if attempt_no >= 2 and mastery < MASTERY_WEAK and max_level < 2:
        level += 1
    if attempt_no == 1 and conf_band == "high":
        level = 1
    return max(1, min(3, level))


# ------------------------------------------------------------------ scoring one finished question
HINT_CREDIT = {0: 0.9, 1: 0.8, 2: 0.65, 3: 0.5}


def outcome_score(kind, solved, attempts, first_try, max_hint):
    """0-1 evidence of independent understanding for the mastery model."""
    if not solved:
        return 0.1
    if kind == "similar":
        return 1.0 if first_try else 0.8
    if first_try and max_hint == 0:
        return 1.0
    return HINT_CREDIT.get(min(max_hint, 3), 0.5)


def stars_for(outcome):
    return int(round(outcome * 3))


# ------------------------------------------------------------------ what next?
def target_difficulty(mastery, harder=False):
    base = 1 if mastery < 0.45 else 2 if mastery < MASTERY_STRONG else 3
    return min(3, base + (1 if harder else 0))


def next_step(last, mastery):
    """Choose the next action from the last finished attempt.

    `last` is a dict with: kind, solved, first_try_correct, max_hint_level, attempts, revealed.
    Returns (action, message).
    """
    if last is None:
        return "start", "Let's start with a question that matches what you need to learn."
    supported = last["max_hint_level"] > 0 or last["attempts"] > 1 or last["revealed"]
    if last["kind"] == "similar":
        if last["solved"]:
            if mastery >= MASTERY_STRONG:
                return "harder", "Brilliant! You solved it on your own. Ready for a more challenging question?"
            return "continue", "You solved it on your own! Let's practise another idea."
        return "simpler", "That one was tricky. Let's read a short explanation, then try a simpler question."
    if last["kind"] == "practice":
        if supported:
            return "similar", "Now try a SIMILAR question on your own. No hints this time. You can do it!"
        if mastery >= MASTERY_STRONG:
            return "harder", "You got that without any help. Let's move to a more challenging question."
        return "continue", "Nice work! Here is the next question."
    return "continue", "Here is your next question."


def pick_question(candidates, mastery_by_concept, action):
    """Pick the practice question: weakest concept first, difficulty matched to mastery."""
    if not candidates:
        return None

    def key(q):
        m = mastery_by_concept.get(q["concept_id"], 0.5)
        target = target_difficulty(m, harder=(action == "harder"))
        if action == "simpler":
            target = 1
        return (round(m, 2), abs(q["difficulty"] - target), q["id"])

    return sorted(candidates, key=key)[0]
