import streamlit as st
import random
import copy

def generate_adsumudi_card(card_difficulty: int, fun_ones: bool = False):
    """
    card_difficulty: 1, 2, or 3
    Target caps:
      1 → ~15
      2 → ~25
      3 → ~40
    Fun Ones → only +/-, target always ≤ 15
    """
    if fun_ones:
        max_target = 15
        ops = ["+", "-"]
    else:
        if card_difficulty == 1:
            max_target = 15
        elif card_difficulty == 2:
            max_target = 25
        else:
            max_target = 40
        ops = ["+", "-", "×", "÷"]

    # Generate 5 outer numbers (positive integers, reasonable size)
    if fun_ones or card_difficulty == 1:
        numbers = [random.randint(1, 9) for _ in range(5)]
    elif card_difficulty == 2:
        numbers = [random.randint(1, 12) for _ in range(5)]
    else:
        numbers = [random.randint(1, 15) for _ in range(5)]

    # Create a solvable target by applying random operations
    # Simple approach: start from one number and build up
    working = numbers[:]
    random.shuffle(working)
    target = working[0]
    used = 1

    for i in range(1, random.randint(2, 5)):
        n = working[i]
        op = random.choice(ops)
        if op == "+":
            target = target + n
        elif op == "-":
            target = abs(target - n)
        elif op == "×":
            target = target * n
        elif op == "÷" and n != 0 and target % n == 0:
            target = target // n
        else:
            target = target + n  # fallback
        used += 1
        if target > max_target:
            # scale back a bit
            target = max(1, target // 2)

    target = max(1, min(target, max_target))

    return {
        "outer": numbers,
        "target": target,
        "original_outer": numbers[:]
    }


def render_hexagon(card, selected_idx=None, highlight_result_idx=None):
    """Simple visual representation using columns + markdown (arcade style)"""
    outer = card["outer"]
    target = card["target"]

    # Positions for a rough hexagon layout using columns
    st.markdown(f"""
    <div style="text-align:center; margin-bottom:10px;">
        <span style="background:linear-gradient(45deg,#ff6b6b,#feca57,#48dbfb,#ff9ff3);
                     -webkit-background-clip:text; -webkit-text-fill-color:transparent;
                     font-size:28px; font-weight:900; letter-spacing:2px;">
            ADSUMUDI
        </span>
    </div>
    """, unsafe_allow_html=True)

    # Top row
    c1, c2, c3 = st.columns([1, 1.2, 1])
    with c1:
        _num_button(outer[0], 0, selected_idx, highlight_result_idx)
    with c2:
        st.markdown(f"""
        <div style="background:#111; color:white; border-radius:50%; width:90px; height:90px;
                    display:flex; align-items:center; justify-content:center; margin:0 auto;
                    font-size:36px; font-weight:bold; border:4px solid #feca57;
                    box-shadow:0 0 20px #feca57;">
            {target}
        </div>
        """, unsafe_allow_html=True)
    with c3:
        _num_button(outer[1], 1, selected_idx, highlight_result_idx)

    # Middle row
    c4, c5, c6 = st.columns([1, 1.2, 1])
    with c4:
        _num_button(outer[2], 2, selected_idx, highlight_result_idx)
    with c5:
        st.write("")  # spacer
    with c6:
        _num_button(outer[3], 3, selected_idx, highlight_result_idx)

    # Bottom
    _, c7, _ = st.columns([1, 1.2, 1])
    with c7:
        _num_button(outer[4], 4, selected_idx, highlight_result_idx)


def _num_button(value, idx, selected_idx, highlight_result_idx):
    is_selected = selected_idx == idx
    is_result = highlight_result_idx == idx
    bg = "#48dbfb" if is_selected else ("#1dd1a1" if is_result else "#2d3436")
    color = "#000" if is_selected or is_result else "#fff"
    border = "3px solid #fff" if is_selected else "2px solid #636e72"

    st.markdown(f"""
    <div style="background:{bg}; color:{color}; border-radius:16px; padding:18px 10px;
                text-align:center; font-size:28px; font-weight:bold; margin:6px;
                border:{border}; cursor:pointer; box-shadow:0 4px 0 #00000055;">
        {value}
    </div>
    """, unsafe_allow_html=True)


def adsumudi_game():
    st.markdown("## 🃏 AdSumudi")
    st.caption("Make the center number using the outer numbers!")

    # Controls
    col_a, col_b, col_c = st.columns(3)
    with col_a:
        play_level = st.selectbox("Play Level", ["Easy", "Medium", "Hard", "Monstrous"], index=0)
    with col_b:
        card_diff = st.select_slider("Card Difficulty", options=[1, 2, 3], value=1,
                                     format_func=lambda x: "★" * x)
    with col_c:
        card_type = st.radio("Card Type", ["Classic", "Fun Ones"], horizontal=True)

    fun_ones = card_type == "Fun Ones"

    # Session state for the current card & interaction
    if "ad_card" not in st.session_state or st.button("🔄 New Card", type="primary"):
        st.session_state.ad_card = generate_adsumudi_card(card_diff, fun_ones)
        st.session_state.ad_selected = None          # first number index
        st.session_state.ad_op = None
        st.session_state.ad_history = []
        st.session_state.ad_message = ""
        st.rerun()

    card = st.session_state.ad_card

    # Operation buttons
    st.markdown("#### Operations")
    ops = ["+", "-"] if fun_ones else ["+", "-", "×", "÷"]
    op_cols = st.columns(len(ops) + 1)
    for i, op in enumerate(ops):
        with op_cols[i]:
            if st.button(op, key=f"op_{op}", use_container_width=True):
                if st.session_state.ad_selected is not None:
                    st.session_state.ad_op = op
                    st.session_state.ad_message = f"Selected {op}. Now click the second number."
                else:
                    st.session_state.ad_message = "Click a number first!"
                st.rerun()

    with op_cols[-1]:
        if st.button("RESET", use_container_width=True):
            st.session_state.ad_card["outer"] = st.session_state.ad_card["original_outer"][:]
            st.session_state.ad_selected = None
            st.session_state.ad_op = None
            st.session_state.ad_message = "Card reset!"
            st.rerun()

    # Render the card
    render_hexagon(card,
                   selected_idx=st.session_state.get("ad_selected"),
                   highlight_result_idx=None)

    # Number selection buttons (because pure visual divs aren't clickable easily)
    st.markdown("#### Click a number")
    num_cols = st.columns(5)
    for i in range(5):
        with num_cols[i]:
            label = str(card["outer"][i])
            if st.button(label, key=f"num_{i}", use_container_width=True):
                if st.session_state.ad_selected is None:
                    # First number
                    st.session_state.ad_selected = i
                    st.session_state.ad_message = f"Selected {label}. Now choose an operation."
                elif st.session_state.ad_op is not None:
                    # Second number → perform operation
                    a_idx = st.session_state.ad_selected
                    b_idx = i
                    if a_idx == b_idx:
                        st.session_state.ad_message = "Pick a different second number!"
                    else:
                        a = card["outer"][a_idx]
                        b = card["outer"][b_idx]
                        op = st.session_state.ad_op
                        result = None
                        try:
                            if op == "+":
                                result = a + b
                            elif op == "-":
                                result = a - b
                            elif op == "×":
                                result = a * b
                            elif op == "÷":
                                if b == 0:
                                    raise ZeroDivisionError
                                if a % b != 0:
                                    st.session_state.ad_message = "Division must be exact (no remainder)!"
                                    result = None
                                else:
                                    result = a // b
                        except Exception:
                            result = None
                            st.session_state.ad_message = "Invalid operation"

                        if result is not None:
                            # Put result in the SECOND number's position (as requested)
                            card["outer"][b_idx] = result
                            # Optionally clear the first number or leave it
                            # For classic AdSumudi feel we leave both but show result in second
                            st.session_state.ad_message = f"{a} {op} {b} = {result}  → placed in slot {b_idx+1}"
                            st.session_state.ad_selected = None
                            st.session_state.ad_op = None

                            # Win check
                            if result == card["target"]:
                                st.session_state.ad_message = f"🎉 ADSUMUDI! You made {card['target']}!"
                                st.balloons()
                else:
                    st.session_state.ad_message = "Choose an operation first!"
                st.rerun()

    if st.session_state.get("ad_message"):
        st.info(st.session_state.ad_message)

    # Simple win detection also if any outer equals target
    if any(n == card["target"] for n in card["outer"]):
        st.success("🎉 You reached the target number! Great job!")
