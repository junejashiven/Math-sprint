import streamlit as st
import random
import time

def speed_round():
    st.markdown("## 🏁 Speed Round")
    st.caption("Answer as fast as you can – pure speed!")

    if "sr_running" not in st.session_state:
        st.session_state.sr_running = False
        st.session_state.sr_score = 0
        st.session_state.sr_start = None

    if not st.session_state.sr_running:
        if st.button("GO!", type="primary", use_container_width=True):
            st.session_state.sr_running = True
            st.session_state.sr_score = 0
            st.session_state.sr_start = time.time()
            st.session_state.sr_q = _make_q()
            st.rerun()
        return

    elapsed = int(time.time() - st.session_state.sr_start)
    st.write(f"Time: {elapsed}s | Score: {st.session_state.sr_score}")

    q = st.session_state.sr_q
    st.markdown(f"# {q['a']} {q['op']} {q['b']}")

    cols = st.columns(4)
    options = q["options"]
    for i, opt in enumerate(options):
        with cols[i]:
            if st.button(str(opt), key=f"sr_{i}", use_container_width=True):
                if opt == q["ans"]:
                    st.session_state.sr_score += 1
                st.session_state.sr_q = _make_q()
                st.rerun()

    if st.button("Stop"):
        st.session_state.sr_running = False
        st.success(f"Final score: {st.session_state.sr_score} in {elapsed}s")
        st.rerun()

def _make_q():
    a = random.randint(2, 15)
    b = random.randint(2, 12)
    op = random.choice(["+", "×"])
    ans = a + b if op == "+" else a * b
    options = [ans]
    while len(options) < 4:
        wrong = ans + random.randint(-8, 8)
        if wrong != ans and wrong > 0 and wrong not in options:
            options.append(wrong)
    random.shuffle(options)
    return {"a":a, "b":b, "op":op, "ans":ans, "options":options}
