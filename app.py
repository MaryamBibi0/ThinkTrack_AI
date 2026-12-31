"""ThinkTrack AI - run with:  streamlit run app.py"""
import streamlit as st

import database as db
import student_views as sv
import teacher_views as tv
import ui

st.set_page_config(page_title="ThinkTrack AI - Grade 7 Science", page_icon="🧠", layout="wide")
db.init_db()
ui.inject_supporting_styles()

ROUTES = {
    "home": sv.home,
    "student_login": sv.student_login,
    "student_dashboard": sv.student_dashboard,
    "topics": sv.topics,
    "topic_home": sv.topic_home,
    "assessment": sv.assessment,
    "assessment_results": sv.assessment_results,
    "practice": sv.practice,
    "progress": sv.progress,
    "teacher_login": tv.teacher_login,
    "teacher_dashboard": tv.teacher_dashboard,
    "student_report": tv.student_report,
}
STUDENT_PAGES = {"student_dashboard", "topics", "topic_home", "assessment", "assessment_results", "practice", "progress"}
TEACHER_PAGES = {"teacher_dashboard", "student_report"}


def _sidebar_profile(name, role):
    st.markdown(f"**:material/account_circle: {ui.esc(name)}**")
    st.caption(role)


page = st.session_state.get("page", "home")
if page in STUDENT_PAGES and not st.session_state.get("student"):
    page = "home"
if page in TEACHER_PAGES and not st.session_state.get("teacher"):
    page = "teacher_login"

with st.sidebar:
    st.markdown("### :material/science: ThinkTrack")
    st.caption("AI learning studio")
    if st.session_state.get("student"):
        s = st.session_state.student
        _sidebar_profile(s["name"], "Student · Grade 7")
        st.caption("Your learning")
        for label, icon, target in [("Dashboard", "dashboard", "student_dashboard"),
                                    ("Topics", "menu_book", "topics"),
                                    ("Learning path", "route", "topic_home"),
                                    ("Practice", "extension", "practice"),
                                    ("My progress", "monitoring", "progress")]:
            if st.button(label, icon=f":material/{icon}:", key=f"nav_{target}",
                         type="primary" if target == page else "secondary", width="stretch"):
                ui.go(target)
        st.caption("Learn · practice · grow")
        if st.button("Log out", icon=":material/logout:", key="sidebar_logout", width="stretch", type="tertiary"):
            ui.logout()
    elif st.session_state.get("teacher"):
        t = st.session_state.teacher
        _sidebar_profile(t["name"], "Teacher workspace")
        st.caption("Classroom")
        for label, icon, target in [("Class dashboard", "analytics", "teacher_dashboard"),
                                    ("Student reports", "assignment_ind", "student_report")]:
            if st.button(label, icon=f":material/{icon}:", key=f"nav_{target}",
                         type="primary" if target == page else "secondary", width="stretch"):
                ui.go(target)
        st.caption("ThinkTrack · science")
        if st.button("Log out", icon=":material/logout:", key="sidebar_logout", width="stretch", type="tertiary"):
            ui.logout()
    else:
        st.caption("Welcome")
        if st.button("Home", icon=":material/home:", key="side_home",
                     type="primary" if page == "home" else "secondary", width="stretch"):
            ui.go("home")

with st.container(key="page_shell"):
    ROUTES[page]()
