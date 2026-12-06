import streamlit as st
import random
from fractions import Fraction

def fraction_frenzy():
    st.markdown("## 🍕 Fraction Frenzy")
    st.caption("Which fraction is larger?")

    if "ff_score" not in st.session_state:
        st.session_state.ff_score = 0
        st.session_state.ff_total = 0

    if st.button("New Challenge") or "ff_left" not in st.session_state:
        a = random.randint(1, 9)
        b = random.randint(a+1, 12)
        c = random.randint(1, 9)
        d = random.randint(c+1, 12)
        st.session_state.ff_left = Fraction(a, b)
        st.session_state.ff_right = Fraction(c, d)

    left = st.session_state.ff_left
    right = st.session_state.ff_right

    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown(f"### {left.numerator}/{left.denominator}")
        if st.button("This is bigger", key="left"):
            _check(left > right)
    with col2:
        st.markdown("### vs")
    with col3:
        st.markdown(f"### {right.numerator}/{right.denominator}")
        if st.button("This is bigger", key="right"):
            _check(right > left)

    st.metric("Score", f"{st.session_state.ff_score} / {st.session_state.ff_total}")

def _check(correct):
    st.session_state.ff_total += 1
    if correct:
        st.session_state.ff_score += 1
        st.success("Correct!")
    else:
        st.error("Nope!")
    # force new
    if "ff_left" in st.session_state:
        del st.session_state.ff_left
    st.rerun()
