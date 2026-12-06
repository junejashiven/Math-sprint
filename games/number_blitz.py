import streamlit as st
import random
import time

def number_blitz():
    st.markdown("## ⚡ Number Blitz")
    st.caption("How many correct answers can you get in 60 seconds?")

    if "blitz_score" not in st.session_state:
        st.session_state.blitz_score = 0
        st.session_state.blitz_start = None
        st.session_state.blitz_q = None
        st.session_state.blitz_running = False

    if not st.session_state.blitz_running:
        if st.button("START 60s BLITZ", type="primary", use_container_width=True):
            st.session_state.blitz_running = True
            st.session_state.blitz_score = 0
            st.session_state.blitz_start = time.time()
            st.session_state.blitz_q = _new_question()
            st.rerun()
        return

    elapsed = time.time() - st.session_state.blitz_start
    remaining = max(0, 60 - int(elapsed))

    st.metric("Time Left", f"{remaining}s")
    st.metric("Score", st.session_state.blitz_score)

    if remaining <= 0:
        st.session_state.blitz_running = False
        st.success(f"Time's up! Final score: {st.session_state.blitz_score}")
        st.balloons()
        return

    q = st.session_state.blitz_q
    st.markdown(f"### {q['a']} {q['op']} {q['b']} = ?")

    answer = st.number_input("Your answer", step=1, key="blitz_ans")
    if st.button("Submit", use_container_width=True):
        if answer == q["ans"]:
            st.session_state.blitz_score += 1
            st.session_state.blitz_q = _new_question()
            st.rerun()
        else:
            st.error("Wrong! Try the next one")
            st.session_state.blitz_q = _new_question()
            st.rerun()

def _new_question():
    op = random.choice(["+", "-", "×"])
    a = random.randint(1, 12)
    b = random.randint(1, 12)
    if op == "+":
        ans = a + b
    elif op == "-":
        a, b = max(a, b), min(a, b)
        ans = a - b
    else:
        ans = a * b
    return {"a": a, "b": b, "op": op, "ans": ans}
