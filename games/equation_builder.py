import streamlit as st
import random

def equation_builder():
    st.markdown("## 🧮 Equation Builder")
    st.caption("Use the numbers and operators to reach the target")

    if "eb_target" not in st.session_state:
        st.session_state.eb_target = random.randint(10, 40)
        st.session_state.eb_nums = [random.randint(1, 9) for _ in range(4)]
        st.session_state.eb_expr = ""

    st.markdown(f"### Target: **{st.session_state.eb_target}**")
    st.write("Available numbers:", st.session_state.eb_nums)

    expr = st.text_input("Build your expression (e.g. 3+5*2)", value=st.session_state.eb_expr)
    st.session_state.eb_expr = expr

    if st.button("Check"):
        try:
            # Very basic safe eval - only allow digits and + - * /
            allowed = set("0123456789+-*/() ")
            if not all(c in allowed for c in expr):
                st.error("Only numbers and + - * / ( ) allowed")
            else:
                result = eval(expr)
                if result == st.session_state.eb_target:
                    st.success("🎉 Perfect!")
                    st.balloons()
                else:
                    st.warning(f"Got {result}, needed {st.session_state.eb_target}")
        except Exception as e:
            st.error("Invalid expression")

    if st.button("New Puzzle"):
        del st.session_state.eb_target
        st.rerun()
