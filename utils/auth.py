import streamlit as st
import random
import string

def init_session():
    defaults = {
        "role": None,               # "teacher" or "student"
        "user_name": None,
        "class_code": None,
        "joined_class": None,
        "assignments": [],
        "generated_questions": [],
        "current_game": None,
        "teacher_classes": {},      # code -> {"name": ..., "students": []}
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

def generate_class_code(length=6):
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=length))

def login_screen():
    st.markdown("## 🚀 Welcome to MathSprint")
    st.markdown("### Arcade Math Adventures for Classrooms")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("#### 👩‍🏫 Teacher Login")
        teacher_name = st.text_input("Your Name", key="t_name")
        if st.button("Enter as Teacher", use_container_width=True, type="primary"):
            if teacher_name.strip():
                st.session_state.role = "teacher"
                st.session_state.user_name = teacher_name.strip()
                # Auto-create a class for demo
                code = generate_class_code()
                st.session_state.class_code = code
                st.session_state.teacher_classes[code] = {
                    "name": f"{teacher_name}'s Class",
                    "students": []
                }
                st.rerun()
            else:
                st.warning("Please enter your name")

    with col2:
        st.markdown("#### 🧑‍🎓 Student Login")
        student_name = st.text_input("Your Name", key="s_name")
        class_code = st.text_input("Class Code from Teacher", key="s_code").upper().strip()
        if st.button("Join Class", use_container_width=True):
            if student_name.strip() and class_code:
                # In real app we'd check DB. Here we accept any code for demo
                # and also accept the teacher's current code
                st.session_state.role = "student"
                st.session_state.user_name = student_name.strip()
                st.session_state.joined_class = class_code
                st.rerun()
            else:
                st.warning("Enter both name and class code")

    st.markdown("---")
    st.info("💡 Demo tip: Teachers get a class code automatically. Students can use that code (or any code) to join.")
