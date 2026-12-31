"""Teacher screens."""
import pandas as pd
import streamlit as st

import analytics
import auth
import charts
import database as db
import independence
import ui
from config import DEFAULT_TOPIC


def _fmt(v, suffix=""):
    return "-" if pd.isna(v) else f"{v:.0f}{suffix}"


def _teacher():
    t = st.session_state.get("teacher")
    if not t:
        ui.go("teacher_login")
    return t


def teacher_login():
    with st.container(key="teacher_login_panel"):
        ui.hero("Teacher Login", "See how your students are learning.", "👩‍🏫")
        tab_login, tab_new = st.tabs(["Log in", "Create teacher account"])
        with tab_login:
            with st.form("t_login"):
                email = st.text_input("Email")
                pw = st.text_input("Password", type="password")
                ok = st.form_submit_button("Log in", type="primary")
            if ok:
                t, msg = auth.login_teacher(email, pw)
                if t:
                    st.session_state.teacher = t
                    ui.go("teacher_dashboard")
                st.error(msg)
        with tab_new:
            with st.form("t_register"):
                name = st.text_input("Full name")
                email = st.text_input("Email", key="reg_email")
                pw = st.text_input("Choose a password (6+ characters)", type="password", key="reg_pw")
                key = st.text_input("Teacher registration key", type="password",
                                    help="Given by your school administrator (default: ThinkTrack2026, change it with TEACHER_KEY).")
                ok = st.form_submit_button("Create account")
            if ok:
                t, msg = auth.register_teacher(name, email, pw, key)
                if t:
                    st.session_state.teacher = t
                    ui.go("teacher_dashboard")
                st.error(msg)
        with st.container(horizontal_alignment="center"):
            if st.button("⬅ Back"):
                ui.go("home")


def _filters():
    n_demo = db.one("SELECT COUNT(*) n FROM students WHERE is_demo=1")["n"]
    include_demo = True
    if n_demo:
        st.warning(f"⚠️ {n_demo} SAMPLE (demo) students are in this database. They are random test data and are "
                   "not real student results.")
        include_demo = st.toggle("Include sample students", value=True)
    return include_demo


def teacher_dashboard():
    t = _teacher()
    topic = DEFAULT_TOPIC
    ui.hero(f"Teacher Dashboard", f"Welcome, {t['name']}", "📊")
    include_demo = _filters()
    d = analytics.students_summary(topic, include_demo)
    if d.empty:
        st.info("No students yet. Students appear here after they log in.")
        return
    matrix = analytics.mastery_matrix(topic, include_demo)

    tabs = st.tabs(["👥 Students", "🧠 Concepts", "🦸 Independence", "📈 Before & after", "🆘 Needs support"])
    with tabs[0]:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Students", len(d), border=True)
        done = d["diagnostic_%"].notna().sum()
        c2.metric("Diagnostic completed", int(done), border=True)
        c3.metric("Avg diagnostic", f"{d['diagnostic_%'].mean():.0f}%" if done else "-", border=True)
        c4.metric("Avg mastery", f"{d['avg_mastery_%'].mean():.0f}%" if d["avg_mastery_%"].notna().any() else "-", border=True)
        st.subheader("Student list (name, email and performance)")
        cols = ["name", "email", "diagnostic_%", "practice_done", "first_try_%", "hints_requested", "avg_attempts",
                "post_%", "challenge_%", "avg_mastery_%", "offloading_score", "independence", "last_active"]
        st.dataframe(d[cols], hide_index=True, width="stretch", alt="Student names and learning performance")
        st.download_button("⬇ Download as CSV", d.drop(columns=["id"]).to_csv(index=False).encode("utf-8"),
                           "thinktrack_students.csv", "text/csv")
    with tabs[1]:
        if matrix.empty:
            st.info("No concept data yet.")
        else:
            st.plotly_chart(charts.class_concept_bar(matrix), width="stretch",
                            alt="Class average mastery across science concepts")
            st.plotly_chart(charts.mastery_heatmap(matrix), width="stretch",
                            alt="Student and concept mastery heatmap")
            weakest = matrix.mean().sort_values().head(3)
            st.warning("Common difficulties in the class: " + ", ".join(f"{c} ({100*m:.0f}%)" for c, m in weakest.items()))
    with tabs[2]:
        if d["offloading_score"].notna().any():
            st.plotly_chart(charts.offloading_bar(d), width="stretch",
                            alt="AI Offloading Score for each student")
            st.plotly_chart(charts.hints_bar(d), width="stretch",
                            alt="Number of hints requested by each student")
        else:
            st.info("No practice data yet.")
        with st.expander("How is the AI Offloading Score calculated?"):
            st.markdown(independence.__doc__)
    with tabs[3]:
        pp = analytics.class_prepost(topic, include_demo)
        if pp.empty:
            st.info("Students need both the diagnostic quiz and the post-assessment.")
        else:
            st.plotly_chart(charts.prepost_class(pp), width="stretch",
                            alt="Diagnostic and post-assessment scores for each student")
            st.metric("Average gain", f"{(pp['post_%'] - pp['diagnostic_%']).mean():+.1f} points")
            st.caption("Small groups and sample data do not prove that the system works. Use real, permitted pilots for that.")
    with tabs[4]:
        need = d[d["needs_support"]]
        if need.empty:
            st.success("No student is flagged right now.")
        else:
            st.dataframe(need[["name", "email", "avg_mastery_%", "offloading_score", "weak_concepts", "support_reason"]],
                         hide_index=True, width="stretch", alt="Students who need learning support")
        st.caption("Flag rules: average mastery below 50%, offloading score 66 or more, or 3+ weak concepts.")


def student_report():
    _teacher()
    topic = DEFAULT_TOPIC
    ui.hero("Student Performance Report", "Individual learning history", "🧾")
    include_demo = _filters()
    d = analytics.students_summary(topic, include_demo)
    if d.empty:
        st.info("No students yet.")
        return
    d["label"] = d["name"] + "  ·  " + d["email"]
    pick = st.selectbox("Student", d["label"].tolist())
    row = d[d["label"] == pick].iloc[0]
    sid = int(row["id"])
    st.markdown(f"### {ui.esc(row['name'])}  \n📧 {ui.esc(row['email'])}")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Diagnostic", _fmt(row["diagnostic_%"], "%"))
    c2.metric("Post-assessment", _fmt(row["post_%"], "%"))
    c3.metric("Hints requested", int(row["hints_requested"]))
    c4.metric("Offloading score", _fmt(row["offloading_score"]))
    st.write(f"**Independence:** {row['independence']}  |  **Weak concepts:** {row['weak_concepts']}  |  "
             f"**Needs support:** {'Yes (' + row['support_reason'] + ')' if row['needs_support'] else 'No'}")

    m = analytics.student_mastery(sid, topic)
    if m["mastery"].notna().any():
        st.plotly_chart(charts.mastery_bar(m), width="stretch", alt="Student mastery by concept")
    off = independence.offloading_score(db.query("SELECT * FROM practice_attempts WHERE student_id=?", (sid,)))
    if off:
        a, b = st.columns(2)
        a.plotly_chart(charts.gauge(off["score"]), width="stretch", alt="Selected student's AI Offloading Score")
        b.markdown("**Score components**")
        b.write(f"- Hint load: {off['hint_load']}\n- Hint rate: {off['hint_rate']}\n- Attempt load: {off['attempt_load']}\n"
                f"- Solved similar question alone: {'-' if off['transfer_success'] is None else off['transfer_success']}")
    tl = analytics.student_timeline(sid)
    if not tl.empty:
        st.plotly_chart(charts.timeline_line(tl), width="stretch", alt="Selected student's learning activity over time")
    hc = analytics.hint_level_counts(sid)
    if not hc.empty:
        st.plotly_chart(charts.hint_levels_bar(hc), width="stretch", alt="Hints used by level for the selected student")

    t1, t2, t3 = st.tabs(["Practice questions", "All answers", "AI interactions"])
    with t1:
        st.dataframe(analytics.attempts_history(sid), hide_index=True, width="stretch", alt="Student practice attempt history")
    with t2:
        st.dataframe(analytics.response_history(sid), hide_index=True, width="stretch", alt="All answers submitted by the student")
    with t3:
        st.dataframe(analytics.ai_history(sid), hide_index=True, width="stretch", alt="AI coaching interactions for the student")
