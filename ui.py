"""Shared UI helpers: styling, navigation and small components."""
import html
from pathlib import Path

import streamlit as st

SUPPORTING_STYLES = """
<style>
.st-key-page_shell {
  animation:tt-page-in 360ms ease-out both;
}
.st-key-home_hero {
  color:#30243A;
  border:1px solid #FFE1C2;
  border-radius:28px;
  padding:28px;
  background:
    radial-gradient(circle at 8% 12%, rgba(255,255,255,.72) 0 42px, transparent 44px),
    radial-gradient(circle at 94% 82%, rgba(255,225,194,.58) 0 72px, transparent 74px),
    linear-gradient(125deg, #FFF0D9 0%, #FFE1C2 52%, #FFF9F1 100%);
  box-shadow:0 10px 32px rgba(80,45,30,.06);
}
.st-key-home_student_card,
.st-key-home_teacher_card,
.st-key-student_login_panel,
.st-key-teacher_login_panel,
.st-key-student_mission_card,
.st-key-question_card,
[class*="st-key-topic_card_"],
[class*="st-key-learning_step_"],
[class*="st-key-hint_box_"] {
  box-sizing:border-box;
  color:#30243A;
  border:1px solid #FFE1C2;
  border-radius:22px;
  padding:24px;
  background:#FFFFFF;
  box-shadow:0 6px 24px rgba(80,45,30,.07);
  transition:transform 250ms ease, box-shadow 250ms ease;
}
.st-key-student_login_panel,
.st-key-teacher_login_panel {
  width:100%;
  max-width:640px;
  margin:0 auto 24px;
}
.st-key-home_student_card:hover,
.st-key-home_teacher_card:hover,
.st-key-student_login_panel:hover,
.st-key-teacher_login_panel:hover,
.st-key-student_mission_card:hover,
.st-key-question_card:hover,
[class*="st-key-topic_card_"]:hover,
[class*="st-key-learning_step_"]:hover,
[class*="st-key-hint_box_"]:hover {
  transform:translateY(-4px);
  box-shadow:0 12px 30px rgba(80,45,30,.11);
}
.st-key-home_student_card,
.st-key-home_teacher_card {
  height:100%;
  min-height:220px;
}
.st-key-home_hero h1 {
  font-size:clamp(38px, 4vw, 48px);
}
.st-key-page_shell button {
  min-height:50px;
  height:50px;
  border-radius:16px;
  font-family:inherit;
  font-size:16px;
  font-weight:600;
  transition:transform 250ms ease, box-shadow 250ms ease, background 250ms ease;
}
.st-key-page_shell button:hover {
  transform:translateY(-2px);
  box-shadow:0 6px 16px rgba(80,45,30,.12);
}
.st-key-page_shell button:focus-visible {
  outline:3px solid #FF9F43;
  outline-offset:3px;
}
.st-key-home_student_cta button {
  height:52px;
  min-height:52px;
  color:#30243A;
  border:0;
  border-radius:16px;
  background:linear-gradient(110deg, #FF9F43 0%, #FFE1C2 100%);
}
.st-key-home_student_cta button:hover {
  background:linear-gradient(110deg, #FFE1C2 0%, #FF9F43 100%);
}
.st-key-home_teacher_cta button {
  height:50px;
  min-height:50px;
  color:#30243A;
  border:1px solid #FFE1C2;
  border-radius:16px;
  background:#FFFFFF;
}
.st-key-home_teacher_cta button:hover {
  background:#FFF0D9;
}
.st-key-student_mission_card {
  background:linear-gradient(125deg, #FFFFFF 0%, #DDF3E8 100%);
}
[class*="st-key-hint_box_"] {
  background:#EDE5FF;
}
.st-key-student_practice_progress [role="progressbar"],
[class*="st-key-assessment_progress_"] [role="progressbar"],
.st-key-practice_mastery_progress [role="progressbar"] {
  overflow:hidden;
  border-radius:999px;
}
.st-key-student_practice_progress [role="progressbar"] > div,
[class*="st-key-assessment_progress_"] [role="progressbar"] > div,
.st-key-practice_mastery_progress [role="progressbar"] > div {
  border-radius:999px;
  transition:width 650ms ease;
}
@keyframes tt-science-float {
  0%,100% {transform:translateY(0) rotate(-1deg);}
  50% {transform:translateY(-7px) rotate(1deg);}
}
.st-key-home_hero img,
.st-key-student_hero_mascot img {
  animation:tt-science-float 4.2s ease-in-out infinite;
  transform-origin:center;
  filter:drop-shadow(0 10px 14px rgba(80,45,30,.1));
}
@keyframes tt-page-in {
  from {opacity:0; transform:translateY(8px);}
  to {opacity:1; transform:translateY(0);}
}
@media (max-width:640px) {
  .st-key-home_hero {padding:18px;}
  .st-key-home_student_card,
  .st-key-home_teacher_card,
  .st-key-student_login_panel,
  .st-key-teacher_login_panel,
  .st-key-student_mission_card,
  .st-key-question_card,
  [class*="st-key-topic_card_"],
  [class*="st-key-learning_step_"],
  [class*="st-key-hint_box_"] {padding:20px;}
}
@media (prefers-reduced-motion: reduce) {
  .st-key-page_shell,
  .st-key-home_student_card,
  .st-key-home_teacher_card,
  .st-key-student_login_panel,
  .st-key-teacher_login_panel,
  .st-key-student_mission_card,
  .st-key-question_card,
  [class*="st-key-topic_card_"],
  [class*="st-key-learning_step_"],
  [class*="st-key-hint_box_"],
  .st-key-page_shell button,
  .st-key-home_hero img,
  .st-key-student_hero_mascot img,
  .st-key-student_practice_progress [role="progressbar"] > div,
  [class*="st-key-assessment_progress_"] [role="progressbar"] > div,
  .st-key-practice_mastery_progress [role="progressbar"] > div {
    animation:none !important;
    transition:none !important;
  }
}
</style>
"""


def inject_supporting_styles():
    st.html(SUPPORTING_STYLES)


def esc(text):
    return html.escape(str(text if text is not None else ""))


def hero(title, subtitle="", emoji="🧠"):
    icon = f"{emoji} " if emoji else ""
    st.markdown(f"# {icon}{esc(title)}")
    if subtitle:
        st.caption(esc(subtitle))


def student_hero(title, subtitle="", emoji="🧠"):
    heading, mascot = st.columns([4.5, 1.2], vertical_alignment="center")
    with heading:
        hero(title, subtitle, emoji)
    with mascot:
        with st.container(key="student_hero_mascot"):
            st.image(
                Path(__file__).parent / "assets" / "science-mascot.svg",
                alt="Friendly student scientist holding a bubbling flask",
                width=160,
            )


def card(text_markdown):
    with st.container(border=True):
        st.markdown(text_markdown)


def question_box(q):
    with st.container(border=True, key="question_card"):
        if q.get("context"):
            st.caption(esc(q["context"]))
        st.markdown(f"**{esc(q['text'])}**")


def hint_box(h, key):
    icon = {1: "💡", 2: "❓", 3: "🪜", 4: "📘"}[h["level"]]
    with st.container(border=True, key=key):
        st.markdown(f"**{icon} {esc(h['label'])}**")
        st.write(esc(h["text"]))


def go(page, **state):
    st.session_state.page = page
    st.session_state.update(state)
    st.rerun()


def logout():
    for k in list(st.session_state.keys()):
        del st.session_state[k]
    st.session_state.page = "home"
    st.rerun()
