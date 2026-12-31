"""AI Offloading Score (0-100) - how much a student relies on AI support.

FORMULA (provisional, NOT scientifically validated; weights are a design choice to be tested):

    Offloading = 100 x weighted mean of
        0.35  HintLoad       mean over practice questions of (highest hint level the student REQUESTED) / 4
        0.20  HintRate       share of practice questions where the student asked for a hint
                             (including asking before attempting)
        0.15  AttemptLoad    mean of (wrong attempts before finishing, capped at 2) / 2
        0.30  NoTransfer     1 - share of 'similar' questions solved independently after guidance
                             (left out, with the other weights rescaled, until the student has any)

Higher = more reliance on hints. 0 = fully independent.
Learning Independence Index = 100 - Offloading Score.
Hints delivered automatically after a wrong answer are NOT counted as requested; they affect
the 'after support' logic and the attempt count only.
"""


def _mean(values):
    values = list(values)
    return sum(values) / len(values) if values else 0.0


def label_for(score):
    if score is None:
        return "Not enough data"
    if score < 33:
        return "Mostly independent"
    if score < 66:
        return "Developing independence"
    return "High reliance on hints"


def offloading_score(attempts):
    """`attempts` = rows of practice_attempts for one student."""
    practice = [a for a in attempts if a["kind"] == "practice" and a["finished"]]
    if not practice:
        return None
    hint_load = _mean(a["requested_level"] / 4 for a in practice)
    hint_rate = _mean(1 if (a["requested_hints"] > 0 or a["early_requests"] > 0) else 0 for a in practice)
    attempt_load = _mean(min(max(a["attempts"] - (1 if a["solved"] else 0), 0), 2) / 2 for a in practice)
    parts = [(0.35, hint_load), (0.20, hint_rate), (0.15, attempt_load)]
    similar = [a for a in attempts if a["kind"] == "similar" and a["finished"]]
    transfer = None
    if similar:
        transfer = _mean(1 if a["solved"] else 0 for a in similar)
        parts.append((0.30, 1 - transfer))
    score = 100 * sum(w * v for w, v in parts) / sum(w for w, _ in parts)
    return {
        "score": round(score, 1),
        "independence_index": round(100 - score, 1),
        "label": label_for(score),
        "hint_load": round(hint_load, 2),
        "hint_rate": round(hint_rate, 2),
        "attempt_load": round(attempt_load, 2),
        "transfer_success": None if transfer is None else round(transfer, 2),
        "n_practice": len(practice),
        "n_similar": len(similar),
    }
