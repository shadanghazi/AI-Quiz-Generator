import json
import os

import streamlit as st
from groq import Groq

st.set_page_config(page_title="AI Quiz Generator", page_icon="🧠", layout="centered")

# Free-tier models on Groq (limits apply, see console.groq.com)
MODELS = {
    "GPT-OSS 20B (fastest)": "openai/gpt-oss-20b",
    "GPT-OSS 120B (best quality)": "openai/gpt-oss-120b",
}


def generate_quiz(client, model, topic, num_questions, difficulty):
    """Ask the model for a quiz and return it as a list of dicts."""
    system_prompt = (
        "You are a quiz generator. Respond ONLY with valid JSON in this exact format:\n"
        '{"questions": [{"question": "...", "options": ["A", "B", "C", "D"], '
        '"answer": "must exactly match one of the options", "explanation": "..."}]}\n'
        "Each question must have exactly 4 options and exactly one correct answer."
    )
    user_prompt = (
        f"Create a {difficulty} difficulty multiple-choice quiz with "
        f"{num_questions} questions about: {topic}."
    )

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.7,
        response_format={"type": "json_object"},
        extra_body={"reasoning_effort": "low"},  # keeps GPT-OSS fast
    )
    data = json.loads(response.choices[0].message.content)
    questions = data["questions"]

    # Basic validation
    valid = []
    for q in questions:
        if (
            isinstance(q.get("options"), list)
            and len(q["options"]) >= 2
            and q.get("answer") in q["options"]
        ):
            valid.append(q)
    if not valid:
        raise ValueError("The model returned an invalid quiz. Please try again.")
    return valid


# ---------- Sidebar ----------
with st.sidebar:
    st.header("⚙️ Settings")
    try:
        default_key = st.secrets.get("GROQ_API_KEY", "")
    except Exception:
        default_key = ""
    api_key = st.text_input(
        "Groq API Key",
        value=default_key or os.getenv("GROQ_API_KEY", ""),
        type="password",
        help="Get a free key at https://console.groq.com/keys",
    )
    model_label = st.selectbox("Model", list(MODELS.keys()))
    model = MODELS[model_label]

# ---------- Main UI ----------
st.title("🧠 AI Quiz Generator")
st.caption("Generate a multiple-choice quiz on any topic, powered by Groq.")

topic = st.text_input("Topic", placeholder="e.g. Solar System, Python basics, World War II")
col1, col2 = st.columns(2)
num_questions = col1.slider("Number of questions", 3, 15, 5)
difficulty = col2.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1)

if st.button("Generate Quiz", type="primary"):
    if not api_key:
        st.error("Please enter your Groq API key in the sidebar.")
    elif not topic.strip():
        st.error("Please enter a topic.")
    else:
        try:
            with st.spinner("Generating your quiz..."):
                client = Groq(api_key=api_key)
                st.session_state.quiz = generate_quiz(
                    client, model, topic.strip(), num_questions, difficulty.lower()
                )
                st.session_state.submitted = False
                st.session_state.quiz_id = st.session_state.get("quiz_id", 0) + 1
        except Exception as e:
            st.error(f"Something went wrong: {e}")

# ---------- Quiz display ----------
quiz = st.session_state.get("quiz")
if quiz:
    st.divider()
    qid = st.session_state.quiz_id
    answers = {}

    for i, q in enumerate(quiz):
        st.subheader(f"Q{i + 1}. {q['question']}")
        answers[i] = st.radio(
            "Choose an answer:",
            q["options"],
            index=None,
            key=f"q_{qid}_{i}",
            disabled=st.session_state.get("submitted", False),
            label_visibility="collapsed",
        )

    if not st.session_state.get("submitted", False):
        if st.button("Submit Answers"):
            st.session_state.submitted = True
            st.rerun()
    else:
        score = 0
        for i, q in enumerate(quiz):
            if answers[i] == q["answer"]:
                score += 1
                st.success(f"Q{i + 1}: Correct ✅  {q.get('explanation', '')}")
            else:
                st.error(
                    f"Q{i + 1}: Wrong ❌  Correct answer: **{q['answer']}**. "
                    f"{q.get('explanation', '')}"
                )
        st.markdown(f"## Your score: {score} / {len(quiz)}")
        if score == len(quiz):
            st.balloons()
