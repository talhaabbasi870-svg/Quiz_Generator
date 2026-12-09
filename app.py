import json
import os
import streamlit as st
from openai import OpenAI

DEFAULT_BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_MODEL = "openai/gpt-oss-120b"

st.set_page_config(page_title="AI Quiz Generator", page_icon="🧠", layout="centered")
st.title("AI Quiz Generator")
st.caption("Generate multiple-choice quizzes from any topic using `openai/gpt-oss-120b`.")

api_key = (
    os.getenv("GROQ_API_KEY")
    or os.getenv("OPENAI_API_KEY")
    or st.text_input(
        "API Key (`GROQ_API_KEY`)",
        type="password",
        help="Set GROQ_API_KEY in your environment or paste your API key.",
    )
)

with st.expander("Endpoint & Model Settings"):
    base_url = st.text_input(
        "Base URL",
        value=os.getenv("LLM_BASE_URL") or DEFAULT_BASE_URL,
        help="OpenAI-compatible endpoint URL (default: Groq).",
    )
    model_name = st.text_input(
        "Model",
        value=os.getenv("LLM_MODEL") or DEFAULT_MODEL,
        help="Model identifier to use for generation.",
    )

col1, col2 = st.columns(2)
with col1:
    topic = st.text_input("Quiz Topic", placeholder="e.g., HTTP status codes & REST APIs")
with col2:
    num_questions = st.slider("Number of Questions", min_value=1, max_value=10, value=5)

difficulty = st.selectbox("Difficulty", ["Beginner", "Intermediate", "Advanced"])


def generate_quiz(
    client: OpenAI,
    model: str,
    quiz_topic: str,
    count: int,
    level: str,
) -> list[dict]:
    system_prompt = (
        "You are a quiz generator. Return ONLY valid JSON matching this schema: "
        '{"questions": [{"question": str, "options": [str, str, str, str], '
        '"answer_index": int, "explanation": str}]}. '
        "answer_index must be an integer from 0 to 3, and options must contain 4 distinct strings."
    )
    user_prompt = (
        f"Create {count} {level.lower()} multiple-choice questions about: {quiz_topic}."
    )

    response = client.chat.completions.create(
        model=model,
        temperature=0.4,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )

    content = response.choices[0].message.content or "{}"
    parsed = json.loads(content)
    questions = parsed.get("questions", [])
    if not isinstance(questions, list) or not questions:
        raise ValueError("Model returned an empty or invalid quiz structure.")
    return questions


if st.button("Generate Quiz", type="primary"):
    if not api_key:
        st.error("Please provide an API key first.")
    elif not topic.strip():
        st.error("Please enter a quiz topic.")
    elif not model_name.strip():
        st.error("Please specify a model name.")
    else:
        try:
            client = OpenAI(
                api_key=api_key.strip(),
                base_url=base_url.strip(),
            )
            with st.spinner("Generating quiz..."):
                st.session_state["quiz"] = generate_quiz(
                    client=client,
                    model=model_name.strip(),
                    quiz_topic=topic.strip(),
                    count=num_questions,
                    level=difficulty,
                )
        except Exception as exc:
            st.error(f"Failed to generate quiz: {exc}")

quiz_data = st.session_state.get("quiz")
if quiz_data:
    st.divider()
    user_answers = {}
    for idx, item in enumerate(quiz_data):
        q_text = item.get("question", f"Question {idx + 1}")
        options = item.get("options", [])
        if len(options) != 4:
            continue
        user_answers[idx] = st.radio(
            f"**Q{idx + 1}. {q_text}**",
            options=options,
            key=f"q_{idx}",
            index=None,
        )

    if st.button("Check Answers"):
        score = 0
        for idx, item in enumerate(quiz_data):
            options = item.get("options", [])
            correct_idx = item.get("answer_index", 0)
            explanation = item.get("explanation", "")
            picked = user_answers.get(idx)

            if isinstance(correct_idx, int) and 0 <= correct_idx < len(options):
                correct_option = options[correct_idx]
                if picked == correct_option:
                    score += 1
                    st.success(f"Q{idx + 1}: Correct! — {explanation}")
                else:
                    st.warning(
                        f"Q{idx + 1}: Your answer: `{picked or 'None'}` | "
                        f"Correct: **{correct_option}** — {explanation}"
                    )
        st.info(f"Final Score: **{score} / {len(quiz_data)}**")
