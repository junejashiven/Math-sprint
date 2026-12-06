import streamlit as st
from utils.config import get_gemini_key

def generate_questions(prompt: str, num_questions: int = 5):
    key = get_gemini_key()
    if not key:
        # Fallback demo questions when no key
        return _demo_questions(prompt, num_questions)

    try:
        import google.generativeai as genai
        genai.configure(api_key=key)
        model = genai.GenerativeModel("gemini-1.5-flash")

        system = f"""You are a math teacher. Generate exactly {num_questions} clear math questions based on this teacher prompt: "{prompt}".

Return ONLY a numbered list of questions, nothing else. Each question should be solvable by students and include the answer in parentheses at the end, like:
1. What is 7 × 8? (56)
"""
        response = model.generate_content(system)
        text = response.text.strip()
        lines = [l.strip() for l in text.split("\n") if l.strip() and (l.strip()[0].isdigit() or l.strip().startswith("-"))]
        return lines[:num_questions] if lines else _demo_questions(prompt, num_questions)
    except Exception as e:
        st.warning(f"Gemini error: {e}. Using demo questions.")
        return _demo_questions(prompt, num_questions)

def _demo_questions(prompt, n):
    base = [
        "What is 12 + 15? (27)",
        "Calculate 9 × 7. (63)",
        "What is 45 ÷ 5? (9)",
        "Solve 23 - 8. (15)",
        "What is 6²? (36)",
        "Find 3/4 of 20. (15)",
        "What is the next prime after 11? (13)",
        "Calculate 15% of 80. (12)",
    ]
    return base[:n]
