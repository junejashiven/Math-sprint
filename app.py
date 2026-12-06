import streamlit as st
from utils.auth import init_session, login_screen
from utils.question_gen import generate_questions
from games.adsumudi import adsumudi_game
from games.number_blitz import number_blitz
from games.fraction_frenzy import fraction_frenzy
from games.equation_builder import equation_builder
from games.math_tower import math_tower
from games.speed_round import speed_round

st.set_page_config(
    page_title="MathSprint",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Arcade-style CSS
st.markdown("""
<style>
    .stApp {
        background: linear-gradient(135deg, #0f0c29, #302b63, #24243e);
        color: #f8f9fa;
    }
    h1, h2, h3 {
        font-family: 'Segoe UI', system-ui, sans-serif;
        text-shadow: 0 0 10px #48dbfb;
    }
    .stButton>button {
        border-radius: 12px;
        font-weight: 700;
        border: 2px solid #48dbfb;
        transition: all 0.15s;
    }
    .stButton>button:hover {
        transform: scale(1.03);
        box-shadow: 0 0 15px #48dbfb;
    }
    div[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #1a1a2e, #16213e);
    }
</style>
""", unsafe_allow_html=True)

init_session()

# ---------- LOGIN ----------
if st.session_state.role is None:
    login_screen()
    st.stop()

# ---------- SIDEBAR ----------
with st.sidebar:
    st.markdown(f"### 👋 Hi, {st.session_state.user_name}")
    st.markdown(f"**Role:** {st.session_state.role.title()}")

    if st.session_state.role == "teacher":
        st.success(f"Class Code: **{st.session_state.class_code}**")
        st.caption("Share this code with your students")

    st.markdown("---")
    st.markdown("### 🎮 Math Games")
    games = {
        "AdSumudi": "adsumudi",
        "Number Blitz": "blitz",
        "Fraction Frenzy": "fraction",
        "Equation Builder": "equation",
        "Math Tower": "tower",
        "Speed Round": "speed"
    }
    for name, key in games.items():
        if st.button(name, use_container_width=True, key=f"game_{key}"):
            st.session_state.current_game = key
            st.rerun()

    st.markdown("---")
    if st.button("🏠 Dashboard", use_container_width=True):
        st.session_state.current_game = None
        st.rerun()

    if st.button("🚪 Log Out", use_container_width=True):
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()

# ---------- MAIN AREA ----------
if st.session_state.current_game:
    # Show selected game
    if st.session_state.current_game == "adsumudi":
        adsumudi_game()
    elif st.session_state.current_game == "blitz":
        number_blitz()
    elif st.session_state.current_game == "fraction":
        fraction_frenzy()
    elif st.session_state.current_game == "equation":
        equation_builder()
    elif st.session_state.current_game == "tower":
        math_tower()
    elif st.session_state.current_game == "speed":
        speed_round()
else:
    # Dashboard
    st.markdown("# 🚀 MathSprint Dashboard")

    if st.session_state.role == "teacher":
        st.markdown("### Teacher Tools")
        st.info(f"Your class code is **{st.session_state.class_code}**. Students use this to join.")

        st.markdown("#### ✨ Generate Questions with AI")
        prompt = st.text_area(
            "Describe the topic or type of questions you want",
            placeholder="e.g. 10 multiplication problems for 3rd grade using numbers up to 12",
            height=100
        )
        num_q = st.slider("Number of questions", 3, 15, 5)

        col1, col2, col3 = st.columns(3)
        with col1:
            if st.button("🎲 Generate Questions", type="primary", use_container_width=True):
                if prompt.strip():
                    with st.spinner("Asking Gemini..."):
                        qs = generate_questions(prompt, num_q)
                        st.session_state.generated_questions = qs
                        st.success("Questions ready!")
                else:
                    st.warning("Please enter a prompt")
        with col2:
            if st.button("📝 Assign to Class", use_container_width=True):
                if st.session_state.generated_questions:
                    st.session_state.assignments.append({
                        "title": prompt[:40] + "...",
                        "questions": st.session_state.generated_questions[:],
                        "code": st.session_state.class_code
                    })
                    st.success("Assigned to your class!")
                else:
                    st.warning("Generate questions first")
        with col3:
            if st.button("🖨️ Printable View", use_container_width=True):
                if st.session_state.generated_questions:
                    st.session_state.show_print = True
                else:
                    st.warning("Generate questions first")

        if st.session_state.get("generated_questions"):
            st.markdown("#### Generated Questions")
            for q in st.session_state.generated_questions:
                st.write(q)

        if st.session_state.get("show_print") and st.session_state.generated_questions:
            st.markdown("---")
            st.markdown("### 🖨️ Printable Worksheet")
            st.markdown(f"**Topic:** {prompt}")
            st.markdown("---")
            for i, q in enumerate(st.session_state.generated_questions, 1):
                # hide answers for printing
                clean = q.split("(")[0].strip()
                st.markdown(f"**{i}.** {clean}")
                st.write("")
            st.caption("Use your browser Print (Ctrl+P / Cmd+P) to save as PDF")

        if st.session_state.assignments:
            st.markdown("#### Your Assignments")
            for a in st.session_state.assignments:
                with st.expander(a["title"]):
                    for q in a["questions"]:
                        st.write(q)

    else:  # student
        st.markdown(f"### Welcome, {st.session_state.user_name}!")
        st.info(f"You joined class: **{st.session_state.joined_class}**")

        st.markdown("#### Your Assignments")
        # In a real app we would fetch from DB by class code.
        # For demo we show any assignments that exist in session (teacher must be same browser)
        if st.session_state.assignments:
            for a in st.session_state.assignments:
                with st.expander(a["title"], expanded=True):
                    for i, q in enumerate(a["questions"], 1):
                        clean = q.split("(")[0].strip()
                        st.markdown(f"**{i}.** {clean}")
                        st.text_input("Your answer", key=f"ans_{i}_{a['title']}")
                    if st.button("Submit Assignment", key=f"sub_{a['title']}"):
                        st.success("Submitted! (demo)")
        else:
            st.write("No assignments yet. Ask your teacher to generate some, or just play the games on the left! 🎮")

st.markdown("---")
st.caption("MathSprint • Arcade Math for Classrooms • Demo Prototype")
