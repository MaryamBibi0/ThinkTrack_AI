# ThinkTrack AI (version 2)

An AI-powered adaptive learning and critical-thinking support system for Grade 7 General Science
(topic: Human Digestive System). It guides students with hints instead of giving answers.

**Core workflow:** Student Attempt -> Response Analysis -> Adaptive Hint -> Student Reflection ->
Independent Practice -> Performance Tracking.

## Setup (Windows, VS Code)

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```
Make sure the terminal is inside the folder that contains `app.py` and `requirements.txt`.

## Logins

- **Student:** type a name and/or an email. New students are created automatically. There is no
  password (classroom prototype), so anyone who knows an email can open that student's page.
- **Teacher:** "Create teacher account" needs the registration key (default `ThinkTrack2026`;
  change it with the `TEACHER_KEY` environment variable). Then log in with email and password.
- The teacher dashboard shows each student's **name, email and performance**.

## What a student does

1. **Diagnostic quiz** (9 MCQs, one per concept). Right/wrong is shown straight away (no answer, no hints).
   Results show strong and weak concepts.
2. **Practice with the AI coach.** Pick an answer and how sure you are, then:
   - the app says **correct or not correct** immediately;
   - if wrong, a hint is given automatically (Level 1, then 2, then 3) and the student can ask for more
     help ("Get a hint") or ("Explain it to me");
   - Level 4 (full explanation) opens after 2 attempts or all clues, or after the 3rd wrong attempt;
   - if correct, the student explains the reasoning; a follow-up question is asked if it is weak;
   - after any help, the next question is a **similar question with no hints** (independent practice).
   - the student can also ask the coach a free question (it will not give away the answer to the open question).
3. **Post-assessment** and **Independent challenge** (no AI) unlock after 5 practice questions.
4. **My progress:** stars, mastery by concept, before/after, hints, independence gauge.

## Adaptive Decision Engine (adaptive.py)

- Hint level after a wrong answer: next level up; a confident wrong answer starts with Level 1;
  weak mastery plus a repeated mistake skips one level.
- Next step: help received -> similar question; no help and strong mastery -> harder question;
  failed the similar question -> simpler question; otherwise weakest concept first with difficulty matched to mastery.
- Concept mastery (0-1) is updated after every assessment and practice question.

## AI Offloading Score (independence.py)

Provisional formula, **not scientifically validated**. Higher = more reliance on hints.
`100 x (0.35 HintLoad + 0.20 HintRate + 0.15 AttemptLoad + 0.30 (1 - SimilarQuestionSuccess))`
(the last term is left out until the student has tried a similar question). Full definition is in
`independence.py` and is shown on the teacher dashboard. Weights must be tested before any claim is made.

## AI integration and fallback mode

Set `ANTHROPIC_API_KEY` to use an LLM for hints (model from `THINKTRACK_MODEL`, default `claude-sonnet-5-5`).
The LLM only sees the approved lesson text, and any hint that leaks the answer is replaced.
**Without a key, everything still works** using the predefined hints and explanations in the question bank.
The LLM path was not tested here without a key.

## Database (SQLite, file `thinktrack.db`, created automatically)

students, teachers, topics, concepts, questions, diagnostic_assessments, student_responses,
hint_requests, practice_attempts, learning_progress, mastery_scores, ai_interactions.
The correct answer is stored only in the backend and is sent to the screen only after a question is finished.

## Files

| File | Purpose |
|---|---|
| app.py | Router and sidebar |
| student_views.py / teacher_views.py | All screens |
| services.py | Attempt checking, hints, reflection, mastery, recommendations |
| adaptive.py, diagnosis.py, independence.py | Decision engine, rubric, offloading score |
| llm_support.py | LLM + fallback hints |
| analytics.py, charts.py | Reports and Plotly charts |
| auth.py, database.py, config.py, content.py, ui.py | Login, storage, settings, helpers |
| data/question_bank.json | 43 questions: 9 diagnostic, 10 practice, 10 similar, 9 post, 5 challenge |
| data/lesson_content.json | Lesson notes |
| seed_demo.py | Sample students for demonstration |

## Sample data and evaluation

`python seed_demo.py 10` creates sample students (marked "demo" and flagged in the dashboard).
They are random and **must not be presented as real results**. For a real evaluation, use real
students with school and parent permission and compare pre- and post-assessment results.

## Limitations

- Only one topic is included. More topics can be added in `question_bank.json`.
- Questions are original drafts. The subject teacher must check them against the PCTB textbook.
- Reasoning is scored by keywords, so a correct answer in other words may be scored low.
- Students have no password.
