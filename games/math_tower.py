import streamlit as st
import random

def math_tower():
    st.markdown("## 🏰 Math Tower")
    st.caption("Climb the tower by solving problems. How high can you go?")

    if "tower_level" not in st.session_state:
        st.session_state.tower_level = 1
        st.session_state.tower_q = None

    level = st.session_state.tower_level
    st.metric("Current Floor", level)

    if st.session_state.tower_q is None:
        max_n = 5 + level * 2
        a = random.randint(1, max_n)
        b = random.randint(1, max_n)
        op = random.choice(["+", "-", "×"][:min(3, 1+level//3)])
        if op == "+":
            ans = a + b
        elif op == "-":
            a, b = max(a,b), min(a,b)
            ans = a - b
        else:
            ans = a * b
        st.session_state.tower_q = {"a":a, "b":b, "op":op, "ans":ans}

    q = st.session_state.tower_q
    st.markdown(f"### Floor {level}:  {q['a']} {q['op']} {q['b']} = ?")

    ans = st.number_input("Answer", step=1, key=f"tower_{level}")
    if st.button("Climb!", use_container_width=True):
        if ans == q["ans"]:
            st.session_state.tower_level += 1
            st.session_state.tower_q = None
            st.success("Correct! Climbing higher...")
            st.rerun()
        else:
            st.error("Wrong answer – the tower shakes!")
            st.session_state.tower_level = max(1, level - 1)
            st.session_state.tower_q = None
            st.rerun()

    if st.button("Restart from Floor 1"):
        st.session_state.tower_level = 1
        st.session_state.tower_q = None
        st.rerun()
