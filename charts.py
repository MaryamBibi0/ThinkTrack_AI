"""Plotly charts for student progress and the teacher dashboard."""
import plotly.express as px
import plotly.graph_objects as go

from config import MASTERY_STRONG, MASTERY_WEAK

GREEN, ORANGE, RED, BLUE, PURPLE = "#DDF3E8", "#FF9F43", "#FFE5E5", "#30243A", "#EDE5FF"


def _layout(fig, height=360):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=40, b=10),
                      font=dict(family="Nunito, sans-serif", size=14),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    return fig


def _mastery_color(m):
    return GREEN if m >= MASTERY_STRONG else ORANGE if m >= MASTERY_WEAK else RED


def mastery_bar(df, title="Concept mastery"):
    d = df.dropna(subset=["mastery"])
    fig = go.Figure(go.Bar(x=d["mastery"] * 100, y=d["concept"], orientation="h",
                           marker_color=[_mastery_color(m) for m in d["mastery"]],
                           text=[f"{m*100:.0f}%" for m in d["mastery"]], textposition="outside"))
    fig.update_layout(title=title, xaxis=dict(range=[0, 110], title="Mastery (%)"), yaxis=dict(autorange="reversed"))
    fig.add_vline(x=MASTERY_STRONG * 100, line_dash="dot", line_color="gray")
    return _layout(fig)


def assessment_bar(concepts, title="Your results by idea"):
    fig = go.Figure(go.Bar(x=[c["pct"] * 100 for c in concepts], y=[c["name"] for c in concepts], orientation="h",
                           marker_color=[GREEN if c["status"] == "strong" else RED for c in concepts]))
    fig.update_layout(title=title, xaxis=dict(range=[0, 100], title="Correct (%)"), yaxis=dict(autorange="reversed"))
    return _layout(fig)


def prepost_bar(pre, post):
    fig = go.Figure(go.Bar(x=["Before (diagnostic)", "After (post-assessment)"], y=[pre, post],
                           marker_color=[BLUE, GREEN], text=[f"{pre:.0f}%", f"{post:.0f}%"], textposition="outside"))
    fig.update_layout(title="Before and after", yaxis=dict(range=[0, 110], title="Score (%)"))
    return _layout(fig, 320)


def timeline_line(df):
    fig = px.line(df, x="step", y="score", markers=True, hover_data=["event", "created_at"],
                  title="Learning activity over time")
    fig.update_layout(xaxis_title="Activity number", yaxis_title="Score")
    return _layout(fig, 320)


def gauge(score, title="AI Offloading Score"):
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=score, title={"text": title},
        gauge={"axis": {"range": [0, 100]}, "bar": {"color": BLUE},
               "steps": [{"range": [0, 33], "color": "#DDF3E8"}, {"range": [33, 66], "color": "#FFF0D9"},
                         {"range": [66, 100], "color": "#FFE5E5"}]}))
    return _layout(fig, 260)


def hint_levels_bar(df):
    d = df.copy()
    d["level"] = d["level"].map(lambda x: f"Level {x}")
    fig = px.bar(d, x="level", y="n", color="trigger", barmode="stack", title="Hints used by level",
                 color_discrete_map={"auto": BLUE, "student": ORANGE})
    fig.update_layout(xaxis_title="", yaxis_title="Number of hints")
    return _layout(fig, 300)


def class_concept_bar(matrix):
    avg = matrix.mean().sort_values()
    fig = go.Figure(go.Bar(x=avg.values * 100, y=avg.index, orientation="h",
                           marker_color=[_mastery_color(m) for m in avg.values],
                           text=[f"{m*100:.0f}%" for m in avg.values], textposition="outside"))
    fig.update_layout(title="Class average mastery by concept (weakest at the top)", xaxis=dict(range=[0, 110]))
    return _layout(fig, 400)


def mastery_heatmap(matrix):
    fig = px.imshow(matrix * 100, color_continuous_scale=["#FFE5E5", "#FFE1C2", "#DDF3E8"],
                    zmin=0, zmax=100, aspect="auto",
                    labels=dict(color="Mastery %"), title="Student × concept mastery (%)")
    return _layout(fig, max(300, 28 * len(matrix) + 120))


def offloading_bar(df):
    d = df.dropna(subset=["offloading_score"]).sort_values("offloading_score")
    fig = px.bar(d, x="offloading_score", y="name", orientation="h", color="independence",
                 color_discrete_map={"Mostly independent": GREEN, "Developing independence": ORANGE,
                                     "High reliance on hints": RED},
                 title="AI Offloading Score by student (lower = more independent)")
    fig.update_layout(xaxis=dict(range=[0, 100]), yaxis_title="")
    return _layout(fig, max(300, 26 * len(d) + 120))


def hints_bar(df):
    d = df.sort_values("hints_requested")
    fig = px.bar(d, x="hints_requested", y="name", orientation="h", title="Hints requested by each student")
    fig.update_layout(yaxis_title="")
    return _layout(fig, max(300, 26 * len(d) + 120))


def prepost_class(df):
    fig = go.Figure()
    fig.add_bar(x=df["name"], y=df["diagnostic_%"], name="Diagnostic (before)", marker_color=BLUE)
    fig.add_bar(x=df["name"], y=df["post_%"], name="Post-assessment (after)", marker_color=GREEN)
    fig.update_layout(barmode="group", title="Before and after, by student", yaxis_title="Score (%)")
    return _layout(fig, 380)
