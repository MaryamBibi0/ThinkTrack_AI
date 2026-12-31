"""Student screens."""
import time
from pathlib import Path

import streamlit as st

import analytics
import auth
import charts
import content
import database as db
import services as svc
import ui
from config import (ASSESSMENT_INSTANT_FEEDBACK, CONFIDENCE_CHOICES, DEFAULT_TOPIC, DIFFICULTY_LABELS,
                    MASTERY_STRONG, POST_UNLOCK_PRACTICE)

ASSESS_TITLES = {"pre": ("🔍 Diagnostic Quiz", "Let's find out what you already know."),
                 "post": ("🏁 Post-Assessment", "Show how much you have learned!"),
                 "challenge": ("🛡️ Independent Challenge", "No hints and no AI help. Use your brain power!")}


def _student():
    s = st.session_state.get("student")
    if not s:
        ui.go("home")
    return s


def _topic():
    return st.session_state.get("topic_id") or DEFAULT_TOPIC


# ------------------------------------------------------------------ home + login
def home():
    with st.container(key="home_hero"):
        intro, illustration = st.columns([1.15, 1], vertical_alignment="center")
        with intro:
            st.badge("Grade 7 science club", icon=":material/auto_awesome:", color="violet")
            ui.hero("ThinkTrack AI", "Big questions. Bright ideas. Your science adventure starts here.", "")
            st.write("Explore the human body, crack fun challenges and collect stars as you learn.")
            badge_columns = st.columns(3)
            badge_columns[0].badge("Explore", icon=":material/explore:", color="blue")
            badge_columns[1].badge("Practice", icon=":material/psychology:", color="violet")
            badge_columns[2].badge("Grow", icon=":material/trending_up:", color="green")
            st.caption("Quick quiz  →  helpful clues  →  stars for your effort")
        with illustration:
            st.image(
                Path(__file__).parent / "assets" / "science-explorer.svg",
                alt="Science lab illustration with a bubbling flask, books, a plant, stars and a lightbulb",
                width="stretch",
            )
    c1, c2 = st.columns(2)
    with c1:
        with st.container(key="home_student_card"):
            st.markdown("### :material/face: Student explorer")
            st.write("Try a quiz, get helpful clues and earn stars for your effort.")
            if st.button("Start my adventure", type="primary", width="stretch", icon=":material/rocket_launch:",
                         key="home_student_cta"):
                ui.go("student_login")
    with c2:
        with st.container(key="home_teacher_card"):
            st.markdown("### :material/co_present: Teacher")
            st.write("See class progress and find out who could use a little help.")
            if st.button("Open teacher space", type="secondary", width="stretch", icon=":material/analytics:",
                         key="home_teacher_cta"):
                ui.go("teacher_login")


def student_login():
    with st.container(key="student_login_panel"):
        ui.student_hero("Student Login", "Type your name or your email to start.", "🎒")
        with st.form("student_login"):
            name = st.text_input("Your name", placeholder="e.g. Ayesha Khan")
            email = st.text_input("Your email (optional, but best)", placeholder="e.g. ayesha@example.com")
            go_btn = st.form_submit_button("Let's go! 🚀", type="primary")
        if go_btn:
            student, msg = auth.login_student(name, email)
            if student is None:
                st.error(msg)
            else:
                st.session_state.student = student
                st.session_state.topic_id = DEFAULT_TOPIC
                st.session_state.flash = msg
                ui.go("student_dashboard")
        st.caption("Your teacher can see your name, email and results.")
        with st.container(horizontal_alignment="center"):
            if st.button("⬅ Back"):
                ui.go("home")


# ------------------------------------------------------------------ dashboard
def student_dashboard():
    s = _student()
    if st.session_state.pop("flash", None):
        st.toast("Welcome! 🎉")
    topic = _topic()
    pc = svc.practice_counts(s["id"], topic)
    off = svc.student_offloading(s["id"])
    mastery = svc.get_mastery(s["id"])
    ui.student_hero(f"Hi {s['name'].split()[0]}! 👋", "Ready for your next science mission?", "🧪")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Stars collected", pc["stars"], border=True)
    c2.metric("Practice questions", f"{pc['done']}/{pc['total']}", border=True)
    c3.metric("Science mastery", f"{100 * sum(mastery.values()) / len(mastery):.0f}%" if mastery else "-", border=True)
    c4.metric("Solo skills", off["label"] if off else "-", border=True)
    with st.container(border=True, key="student_mission_card"):
        st.markdown("### :material/biotech: Your science mission")
        st.write("Every question you try helps you grow. Keep going - you’ve got this!")
        st.badge(f"{pc['stars']} stars earned", icon=":material/star:", color="orange")
        if pc["done"] >= POST_UNLOCK_PRACTICE:
            st.badge("Solo challenge unlocked", icon=":material/lock_open:", color="green")
        else:
            remaining = POST_UNLOCK_PRACTICE - pc["done"]
            st.badge(f"{remaining} questions until your solo challenge", icon=":material/flag:", color="violet")
        progress = pc["done"] / pc["total"] if pc["total"] else 0
        with st.container(key="student_practice_progress"):
            st.progress(progress, text=f"{pc['done']} of {pc['total']} practice questions answered")
        if st.button("Continue learning", type="primary", icon=":material/arrow_forward:"):
            ui.go("topic_home")
        if st.button("Browse topics", icon=":material/menu_book:"):
            ui.go("topics")


def topics():
    _student()
    ui.student_hero("Choose a Topic", "General Science · Grade 7", "📚")
    for t in content.topics():
        n_concepts = len(content.concepts(t["id"]))
        with st.container(border=True, key=f"topic_card_{t['id']}"):
            left, right = st.columns([5, 1], vertical_alignment="center")
            with left:
                st.markdown(f"### {t['icon']} {ui.esc(t['name'])}")
                st.write(ui.esc(t['description']))
                st.caption(f"{n_concepts} ideas to learn")
            with right:
                if st.button("Open", key=f"open_{t['id']}", type="primary", width="stretch",
                             icon=":material/arrow_forward:"):
                    ui.go("topic_home", topic_id=t["id"])


def topic_home():
    s = _student()
    topic = _topic()
    t = db.one("SELECT * FROM topics WHERE id=?", (topic,))
    ui.student_hero(f"{t['icon']} {t['name']}", "Your learning path", "🗺️")
    pre = svc.latest_assessment(s["id"], topic, "pre")
    post = svc.latest_assessment(s["id"], topic, "post")
    chal = svc.latest_assessment(s["id"], topic, "challenge")
    pc = svc.practice_counts(s["id"], topic)
    unlocked = pc["done"] >= POST_UNLOCK_PRACTICE

    def row(title, desc, status, label, page, enabled=True, kind=None):
        with st.container(border=True, key=f"learning_step_{kind or page}"):
            c1, c2 = st.columns([4, 1], vertical_alignment="center")
            with c1:
                st.markdown(f"**{title}**")
                st.caption(desc)
                st.caption(status)
            if c2.button(label, key=f"act_{page}_{kind}", disabled=not enabled, width="stretch"):
                ui.go(page, assess_kind=kind) if kind else ui.go(page)

    row(":material/search: 1. Warm-up quiz", "Try 9 quick questions to see what you already know.",
        f"✅ Done · {pre['score']}/{pre['total']}" if pre else "⏳ Pending",
        "Results" if pre else "Start", "assessment_results" if pre else "assessment", kind="pre")
    row(":material/extension: 2. Practice with your AI coach", "Try a question, use clues and practise a similar one on your own.",
        f"{pc['done']}/{pc['total']} questions done" if pre else "🔒 Finish the diagnostic quiz first",
        "Continue" if pc["done"] else "Start", "practice", enabled=bool(pre))
    row(":material/emoji_events: 3. Progress quiz", "See how much your science thinking has grown.",
        f"✅ Done · {post['score']}/{post['total']}" if post else
        ("⏳ Pending" if unlocked else f"🔒 Finish {POST_UNLOCK_PRACTICE} practice questions first"),
        "Results" if post else "Start", "assessment_results" if post else "assessment", enabled=unlocked or bool(post), kind="post")
    row(":material/shield: 4. Solo challenge", "Try 5 new questions using your own brain power.",
        f"✅ Done · {chal['score']}/{chal['total']}" if chal else ("⏳ Pending" if unlocked else "🔒 Locked"),
        "Results" if chal else "Start", "assessment_results" if chal else "assessment", enabled=unlocked or bool(chal),
        kind="challenge")
    row(":material/trending_up: 5. My progress", "Check your stars, science skills and solo wins.", "", "Open", "progress")


# ------------------------------------------------------------------ assessments (diagnostic / post / challenge)
def assessment():
    s = _student()
    topic = _topic()
    kind = st.session_state.get("assess_kind", "pre")
    title, sub = ASSESS_TITLES[kind]
    ui.student_hero(title, sub, "📝")
    state = st.session_state.get("assess")
    if not state or state["kind"] != kind:
        info = svc.start_assessment(s["id"], topic, kind)
        todo = [q for q in info["qids"] if q not in info["answered"]]
        state = st.session_state.assess = {"kind": kind, "id": info["id"], "qids": info["qids"], "todo": todo,
                                          "t0": time.time(), "feedback": None}
    if not state["todo"]:
        svc.complete_assessment(state["id"])
        st.session_state.pop("assess", None)
        ui.go("assessment_results", assess_kind=kind)
    qid = state["todo"][0]
    total = len(state["qids"])
    with st.container(key=f"assessment_progress_{state['id']}"):
        st.progress((total - len(state["todo"])) / total,
                    text=f"Question {total - len(state['todo']) + 1} of {total}")
    q = svc.public_question(qid)
    ui.question_box(q)

    if state["feedback"] is not None:  # instant right/wrong (no answer, no hints)
        if state["feedback"]:
            st.success("✅ Correct! Well done!")
        else:
            st.error("❌ Not correct. Keep going!")
        if st.button("Next ➜", type="primary"):
            state["todo"].pop(0)
            state["feedback"] = None
            state["t0"] = time.time()
            st.rerun()
        return

    opts = svc.shuffled_options(s["id"], q)
    with st.form(f"form_{state['id']}_{qid}"):
        choice = st.radio("Choose your answer", [t for _, t in opts], index=None)
        conf = st.radio("How sure are you?", list(CONFIDENCE_CHOICES), horizontal=True, index=None)
        reasoning = ""
        if kind == "challenge":
            reasoning = st.text_area("Explain why you chose it (a few words)", height=80)
        submitted = st.form_submit_button("Submit", type="primary")
    if submitted:
        if choice is None or conf is None:
            st.error("Please choose an answer and tell me how sure you are.")
        else:
            oid = next(k for k, t in opts if t == choice)
            res = svc.submit_assessment_answer(state["id"], s["id"], qid, oid, CONFIDENCE_CHOICES[conf], reasoning,
                                               time.time() - state["t0"])
            if kind != "challenge" and ASSESSMENT_INSTANT_FEEDBACK:
                state["feedback"] = res["is_correct"]
            else:
                state["todo"].pop(0)
                state["t0"] = time.time()
            st.rerun()


def assessment_results():
    s = _student()
    topic = _topic()
    kind = st.session_state.get("assess_kind", "pre")
    a = svc.latest_assessment(s["id"], topic, kind)
    if not a:
        ui.go("topic_home")
    summ = svc.assessment_summary(a["id"])
    ui.student_hero(ASSESS_TITLES[kind][0] + " · Results", "Here is how you did!", "🎯")
    c1, c2 = st.columns(2)
    c1.metric("Score", f"{summ['score']}/{summ['total']}")
    c2.metric("Percent", f"{100 * summ['pct']:.0f}%")
    if summ["pct"] >= 0.8:
        st.balloons()
    st.plotly_chart(charts.assessment_bar(summ["concepts"]), width="stretch",
                    alt="Assessment scores for each science concept")
    strong = [c["name"] for c in summ["concepts"] if c["status"] == "strong"]
    weak = [c["name"] for c in summ["concepts"] if c["status"] != "strong"]
    if kind == "pre":
        st.success("💪 Strong ideas: " + (", ".join(strong) if strong else "none yet. That's okay, we will learn together!"))
        st.warning("🌱 Ideas to improve: " + (", ".join(weak) if weak else "none. Excellent!"))
        st.info("Your AI coach will start with the ideas that need the most help.")
    if kind == "post":
        pre = svc.latest_assessment(s["id"], topic, "pre")
        if pre:
            st.plotly_chart(charts.prepost_bar(100 * pre["score"] / pre["total"], 100 * summ["pct"]),
                            width="stretch", alt="Before and after assessment scores")
    if kind == "challenge":
        st.subheader("Review")
        for r in summ["rows"]:
            ans = svc.reveal(r["question_id"])
            with st.expander(("✅ " if r["is_correct"] else "❌ ") + r["text"]):
                st.write(f"**Correct answer:** {ans['correct_text']}")
                st.caption(ans["explanation"])
    b1, b2 = st.columns(2)
    if b1.button("⬅ Back to my path"):
        ui.go("topic_home")
    if kind == "pre" and b2.button("Start practice ➜", type="primary"):
        ui.go("practice")


# ------------------------------------------------------------------ practice: the problem-solving interface
def _new_practice(s, topic):
    rec = svc.next_recommendation(s["id"], topic)
    if rec["qid"] is None:
        return None
    aid = svc.begin_practice(s["id"], rec["qid"], rec["kind"])
    return {"attempt_id": aid, "qid": rec["qid"], "rec": rec, "kind": rec["kind"], "hints": [], "stage": "answer",
            "last": None, "t0": time.time(), "reflect": None, "summary": None, "msg": None, "chat": []}


def practice():
    s = _student()
    topic = _topic()
    if not svc.latest_assessment(s["id"], topic, "pre"):
        st.warning("Please finish the diagnostic quiz first.")
        if st.button("Go to the quiz"):
            ui.go("assessment", assess_kind="pre")
        return
    p = st.session_state.get("prac")
    if p is None:
        p = st.session_state.prac = _new_practice(s, topic)
        if p is None:
            ui.student_hero("Practice complete!", "You answered every practice question.", "🏆")
            st.balloons()
            if st.button("Back to my path", type="primary"):
                ui.go("topic_home")
            return
    q = svc.public_question(p["qid"])
    concept = db.one("SELECT name FROM concepts WHERE id=?", (q["concept_id"],))["name"]
    independent = p["kind"] == "similar"
    ui.student_hero("Practice with your AI Coach", f"Idea: {concept} · {DIFFICULTY_LABELS[q['difficulty']]}", "🧩")
    st.info("🎯 " + p["rec"]["message"])
    if independent:
        st.warning("🛡️ Independent mode: no hints for this one. Show what you can do!")

    ui.question_box(q)
    for hint_index, h in enumerate(p["hints"]):
        ui.hint_box(h, key=f"hint_box_{hint_index}")

    stage = p["stage"]
    if stage == "answer":
        _answer_stage(s, p, q, independent)
    elif stage == "reflect":
        _reflect_stage(s, p, q)
    else:
        _done_stage(s, p, q)
    if stage != "done":
        _coach_box(s, p)


def _answer_stage(s, p, q, independent):
    if p["last"] is not None and not p["last"]["is_correct"]:
        st.error("❌ Not correct yet. Don't worry, mistakes help us learn!" +
                 (" Read the hint above and try again." if p["hints"] else ""))
    attempts_made = p["last"]["attempt_no"] if p["last"] else 0
    opts = svc.shuffled_options(s["id"], q)
    with st.form(f"form_{p['attempt_id']}_{attempts_made}"):
        choice = st.radio("Choose your answer", [t for _, t in opts], index=None)
        conf = st.radio("How sure are you?", list(CONFIDENCE_CHOICES), horizontal=True, index=None)
        submitted = st.form_submit_button("Check my answer ✔", type="primary")
    if submitted:
        if choice is None or conf is None:
            st.error("Please choose an answer and tell me how sure you are.")
        else:
            oid = next(k for k, t in opts if t == choice)
            res = svc.submit_practice_answer(p["attempt_id"], oid, CONFIDENCE_CHOICES[conf], time.time() - p["t0"])
            p["last"] = res
            p["t0"] = time.time()
            if res["hint"]:
                p["hints"].append(res["hint"])
            if res["is_correct"]:
                p["stage"] = "done" if independent else "reflect"
            elif res["final"]:
                p["stage"] = "done"
            st.rerun()

    if not independent:
        c1, c2 = st.columns(2)
        if c1.button("💡 Get a hint"):
            r = svc.request_hint(p["attempt_id"])
            if r["ok"]:
                p["hints"].append(r)
                st.rerun()
            st.info(r["msg"])
        if c2.button("📘 Explain it to me"):
            r = svc.explain_it(p["attempt_id"])
            if r["ok"]:
                p["hints"].append(r)
                p["stage"] = "done"
                st.rerun()
            st.info(r["msg"])


def _reflect_stage(s, p, q):
    st.success("✅ Correct! Great job! 🎉")
    st.markdown("**Now explain your thinking.** Why is this the right answer? Write it in your own words.")
    text = st.text_area("My explanation", key=f"refl_{p['attempt_id']}", height=100)
    c1, c2 = st.columns(2)
    if c1.button("Check my thinking 🧠", type="primary"):
        if len(text.split()) < 3:
            st.error("Please write a few words.")
        else:
            p["reflect"] = svc.submit_reflection(p["attempt_id"], text)
            st.rerun()
    if p["reflect"]:
        (st.success if p["reflect"]["level"] == "good" else st.info)(p["reflect"]["text"])
        label = "Continue ➜" if p["reflect"]["level"] == "good" else "Continue anyway ➜"
        if c2.button(label):
            p["stage"] = "done"
            st.rerun()
    elif c2.button("Skip for now"):
        p["stage"] = "done"
        st.rerun()


def _done_stage(s, p, q):
    if p["summary"] is None:
        p["summary"] = svc.finish_practice(p["attempt_id"])
    sm = p["summary"]
    ans = svc.reveal(p["qid"])
    solved = p["last"] is not None and p["last"]["is_correct"]
    if solved:
        st.balloons() if sm["outcome"] >= 0.9 else None
        st.success(f"{'⭐' * max(sm['stars'], 1)}  You solved it!")
    else:
        st.warning("Let's learn this one together, and you will get a similar question to try on your own.")
    st.markdown(f"**Correct answer:** {ans['correct_text']}")
    st.caption("📘 " + ans["explanation"])
    with st.container(key="practice_mastery_progress"):
        st.progress(min(sm["mastery_after"], 1.0),
                    text=f"Mastery of this idea: {100 * sm['mastery_after']:.0f}%")
    st.info("➡️ Next: " + sm["recommendation"]["message"])
    if st.button("Next question ➜", type="primary"):
        st.session_state.prac = None
        st.rerun()


def _coach_box(s, p):
    with st.expander("💬 Ask your AI coach a question"):
        q_text = st.text_input("Your question", key=f"chat_{p['attempt_id']}")
        if st.button("Ask", key=f"ask_{p['attempt_id']}") and q_text.strip():
            p["chat"].append((q_text, svc.ask_coach(s["id"], q_text, p["attempt_id"])["text"]))
        for you, bot in reversed(p["chat"]):
            st.markdown(f"🧑 **You:** {ui.esc(you)}")
            st.markdown(f"🤖 **Coach:** {ui.esc(bot)}")


# ------------------------------------------------------------------ progress
def progress():
    s = _student()
    topic = _topic()
    ui.student_hero("My Progress", "See how much you are growing!", "📈")
    pc = svc.practice_counts(s["id"], topic)
    c1, c2, c3 = st.columns(3)
    c1.metric("⭐ Stars", pc["stars"])
    c2.metric("✅ Practice done", f"{pc['done']}/{pc['total']}")
    off = svc.student_offloading(s["id"])
    c3.metric("🦸 Independence", off["label"] if off else "-")
    pre, post = svc.latest_assessment(s["id"], topic, "pre"), svc.latest_assessment(s["id"], topic, "post")
    if pre and post:
        st.plotly_chart(charts.prepost_bar(100 * pre["score"] / pre["total"], 100 * post["score"] / post["total"]),
                        width="stretch", alt="Student diagnostic and post-assessment scores")
    m = analytics.student_mastery(s["id"], topic)
    if m["mastery"].notna().any():
        st.plotly_chart(charts.mastery_bar(m), width="stretch", alt="Student mastery by concept")
        weak = m[m["mastery"] < 0.5]["concept"].tolist()
        if weak:
            st.warning("🌱 Keep practising: " + ", ".join(weak))
    tl = analytics.student_timeline(s["id"])
    if not tl.empty:
        st.plotly_chart(charts.timeline_line(tl), width="stretch", alt="Student learning activity over time")
    hc = analytics.hint_level_counts(s["id"])
    if not hc.empty:
        st.plotly_chart(charts.hint_levels_bar(hc), width="stretch", alt="Hints used by level and trigger")
    if off:
        st.plotly_chart(charts.gauge(off["score"]), width="stretch", alt="AI Offloading Score for the student")
        st.caption("Lower is better: it means you are solving more questions on your own.")
    if st.button("⬅ Back"):
        ui.go("topic_home")
