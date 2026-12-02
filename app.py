import json
import math
import os
import random
import urllib.error
import urllib.request
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

GEMINI_MODELS = ("gemini-2.5-flash", "gemini-2.0-flash")

ADVANCED_TOPICS_G1_G4 = (
    "calculus",
    "pre-algebra",
    "pre algebra",
    "prealgebra",
    "algebra",
    "trigonometry",
    "trig",
    "integral",
    "derivative",
    "logarithm",
    "quadratic",
    "polynomial",
)


def _clamp_grade(raw_grade):
    try:
        g = int(raw_grade)
    except (TypeError, ValueError):
        g = 8
    return max(1, min(12, g))


def _check_grade_topic_compatibility(prompt_text: str, grade: int):
    lower = (prompt_text or "").strip().lower()
    if 1 <= grade <= 4:
        for kw in ADVANCED_TOPICS_G1_G4:
            if kw in lower:
                return False, f"Cannot generate a sprint for Grade {grade} on '{prompt_text.strip()}'. Topics like calculus, algebra, trigonometry, and pre-algebra are reserved for upper grades."
    return True, None


def _random_distractors(correct_val, count=3, min_val=0):
    offsets = [-10, -6, -4, -3, -2, -1, 1, 2, 3, 4, 6, 10, 15]
    random.shuffle(offsets)
    distractors = []
    for off in offsets:
        cand = correct_val + off
        if cand != correct_val and cand >= min_val and str(cand) not in distractors:
            distractors.append(str(cand))
        if len(distractors) == count:
            break
    fallback = max(min_val, correct_val + 12)
    while len(distractors) < count:
        if str(fallback) not in distractors and fallback != correct_val:
            distractors.append(str(fallback))
        fallback += 5
    return distractors


def _q_grade_1(idx: int):
    a = random.randint(2, 9)
    b = random.randint(1, 9)
    ans = a + b
    opts = [str(ans)] + _random_distractors(ans, min_val=1)
    random.shuffle(opts)
    return {
        "id": f"g1-add-{idx}-{random.randint(100,999)}",
        "topic": "Grade 1 · Simple Addition",
        "grade": 1,
        "prompt": f"What is ${a} + {b}$?",
        "options": opts,
        "answer": str(ans),
        "hint": f"Count forward starting from ${a}$ by adding ${b}$.",
        "steps": [f"Add ${a}$ and ${b}$ to get ${ans}$."]
    }


def _q_grade_2(idx: int):
    start = random.randint(20, 50)
    sub = random.randint(5, 15)
    ans = start - sub
    opts = [str(ans)] + _random_distractors(ans, min_val=1)
    random.shuffle(opts)
    return {
        "id": f"g2-sub-{idx}-{random.randint(100,999)}",
        "topic": "Grade 2 · Subtraction",
        "grade": 2,
        "prompt": f"What is ${start} - {sub}$?",
        "options": opts,
        "answer": str(ans),
        "hint": f"Subtract ${sub}$ from ${start}$.",
        "steps": [f"${start} - {sub} = {ans}$."]
    }


def _q_grade_3(idx: int):
    r = random.randint(2, 6)
    c = random.randint(2, 9)
    ans = r * c
    opts = [str(ans)] + _random_distractors(ans, min_val=1)
    random.shuffle(opts)
    return {
        "id": f"g3-mul-{idx}-{random.randint(100,999)}",
        "topic": "Grade 3 · Multiplication",
        "grade": 3,
        "prompt": f"What is ${r} \\times {c}$?",
        "options": opts,
        "answer": str(ans),
        "hint": f"Multiply ${r}$ by ${c}$.",
        "steps": [f"${r} \\times {c} = {ans}$."]
    }


def _q_grade_4_5(grade: int, idx: int):
    pct = random.choice([10, 20, 25, 50])
    base = random.choice([20, 40, 60, 100, 200])
    ans = (pct * base) // 100
    opts = [str(ans)] + _random_distractors(ans, min_val=1)
    random.shuffle(opts)
    return {
        "id": f"g{grade}-pct-{idx}-{random.randint(100,999)}",
        "topic": f"Grade {grade} · Fractions & Percentages",
        "grade": grade,
        "prompt": f"What is ${pct}\\%$ of ${base}$?",
        "options": opts,
        "answer": str(ans),
        "hint": f"$\\frac{{{pct}}}{{100}} \\times {base}$.",
        "steps": [f"$\\frac{{{pct}}}{{100}} \\times {base} = {ans}$."]
    }


def _q_pre_algebra(grade: int, idx: int):
    """Grade 6-8 Pre-Algebra equations, integers, and proportions (with raw LaTeX backslashes preserved)."""
    rot = idx % 3
    if rot == 0:
        a = random.randint(2, 6)
        x = random.randint(3, 15)
        b = random.randint(4, 20)
        c = a * x + b
        opts = [str(x)] + _random_distractors(x, min_val=1)
        random.shuffle(opts)
        return {
            "id": f"alg-eq-{grade}-{idx}-{random.randint(100,999)}",
            "topic": f"Grade {grade} · Pre-Algebra Equations",
            "grade": grade,
            "prompt": f"Solve for $x$: ${a}x + {b} = {c}$",
            "options": opts,
            "answer": str(x),
            "hint": f"Subtract ${b}$ from both sides, then divide by ${a}$.",
            "steps": [
                f"${a}x = {c} - {b} = {c - b}$",
                f"$x = \\frac{{{c - b}}}{{{a}}} = {x}$"
            ]
        }
    elif rot == 1:
        coeff = random.choice([-5, -4, -3, 3, 4, 5])
        val = random.choice([-8, -6, -4, 4, 6, 8])
        const = random.choice([-12, -10, 10, 15])
        ans = coeff * val + const
        const_str = f"+ {const}" if const >= 0 else f"- {abs(const)}"
        opts = [str(ans)] + _random_distractors(ans, min_val=-60)
        random.shuffle(opts)
        return {
            "id": f"alg-int-{grade}-{idx}-{random.randint(100,999)}",
            "topic": f"Grade {grade} · Integer Expressions",
            "grade": grade,
            "prompt": f"Evaluate the expression ${coeff}x {const_str}$ when $x = {val}$.",
            "options": opts,
            "answer": str(ans),
            "hint": f"Substitute $x = {val}$ into the expression and follow order of operations.",
            "steps": [
                f"${coeff}({val}) {const_str} = {coeff * val} {const_str} = {ans}$"
            ]
        }
    else:
        num1 = random.randint(2, 6)
        den1 = random.randint(3, 8)
        factor = random.randint(3, 7)
        ans = num1 * factor
        unknown_den = den1 * factor
        opts = [str(ans)] + _random_distractors(ans, min_val=1)
        random.shuffle(opts)
        return {
            "id": f"alg-prop-{grade}-{idx}-{random.randint(100,999)}",
            "topic": f"Grade {grade} · Ratios & Proportions",
            "grade": grade,
            "prompt": f"Solve the proportion for $y$: $\\frac{{{num1}}}{{{den1}}} = \\frac{{y}}{{{unknown_den}}}$",
            "options": opts,
            "answer": str(ans),
            "hint": "Cross-multiply or scale both sides by the same multiplier.",
            "steps": [
                f"The denominator was multiplied by $\\frac{{{unknown_den}}}{{{den1}}} = {factor}$.",
                f"Multiply the numerator by ${factor}$: $y = {num1} \\times {factor} = {ans}$."
            ]
        }


def _q_upper_math(grade: int, idx: int, lower: str):
    if "trig" in lower:
        choices = [
            ("What is $\\sin(30^\\circ)$?", "$\\frac{1}{2}$", ["$\\frac{1}{2}$", "$\\frac{\\sqrt{3}}{2}$", "$1$", "$0$"], "Recall the $30^\\circ\\text{-}60^\\circ\\text{-}90^\\circ$ triangle ratio.", ["In a $30^\\circ\\text{-}60^\\circ\\text{-}90^\\circ$ right triangle, the side opposite $30^\\circ$ is half the hypotenuse: $\\sin(30^\\circ) = \\frac{1}{2}$."]),
            ("What is $\\cos(60^\\circ)$?", "$\\frac{1}{2}$", ["$\\frac{1}{2}$", "$\\frac{\\sqrt{2}}{2}$", "$\\frac{\\sqrt{3}}{2}$", "$0$"], "Use the cofunction identity $\\cos(60^\\circ) = \\sin(30^\\circ)$.", ["$\\cos(60^\\circ) = \\frac{1}{2}$."]),
            ("What is $\\tan(45^\\circ)$?", "$1$", ["$1$", "$0$", "$\\sqrt{3}$", "$\\frac{1}{2}$"], "In a $45^\\circ\\text{-}45^\\circ\\text{-}90^\\circ$ triangle, opposite and adjacent legs are equal.", ["$\\tan(45^\\circ) = \\frac{\\text{opposite}}{\\text{adjacent}} = 1$."]),
        ]
        p, ans, opts, hint, steps = choices[idx % len(choices)]
        random.shuffle(opts)
        return {
            "id": f"trig-{grade}-{idx}-{random.randint(100,999)}",
            "topic": f"Grade {grade} · Trigonometry",
            "grade": grade,
            "prompt": p,
            "options": opts,
            "answer": ans,
            "hint": hint,
            "steps": steps
        }
    elif "calc" in lower or "deriv" in lower or "integral" in lower:
        n_pow = random.randint(2, 5)
        coeff = random.randint(2, 6)
        new_c = coeff * n_pow
        new_p = n_pow - 1
        ans = f"${new_c}x^{new_p}$" if new_p > 1 else f"${new_c}x$"
        opts = [ans, f"${coeff}x^{new_p}$", f"${new_c}x^{n_pow}$", f"${coeff + n_pow}x^{new_p}$"]
        random.shuffle(opts)
        return {
            "id": f"calc-{grade}-{idx}-{random.randint(100,999)}",
            "topic": f"Grade {grade} · Calculus Derivatives",
            "grade": grade,
            "prompt": f"Find the derivative $\\frac{{d}}{{dx}}\\left({coeff}x^{n_pow}\\right)$.",
            "options": opts,
            "answer": ans,
            "hint": "Apply the power rule: $\\frac{d}{dx}(ax^n) = a \\cdot n x^{n-1}$.",
            "steps": [
                f"Multiply the coefficient ${coeff}$ by the exponent ${n_pow}$ and reduce the power by $1$: ${coeff} \\cdot {n_pow}x^{{{n_pow}-1}} = {ans.strip('$')}$."
            ]
        }
    else:
        return _q_pre_algebra(grade, idx)


def generate_questions(user_prompt: str, count: int, grade: int):
    grade = _clamp_grade(grade)
    cleaned = (user_prompt or "").strip()
    lower = cleaned.lower()

    questions = []
    for i in range(count):
        if grade == 1:
            q = _q_grade_1(i)
        elif grade == 2:
            q = _q_grade_2(i)
        elif grade == 3:
            q = _q_grade_3(i)
        elif grade == 4:
            q = _q_grade_4_5(grade, i)
        elif grade == 5:
            q = _q_grade_4_5(grade, i)
        elif grade in (6, 7, 8):
            q = _q_pre_algebra(grade, i)
        else:
            q = _q_upper_math(grade, i, lower)

        q["number"] = i + 1
        questions.append(q)

    topic_label = f"Grade {grade} · {cleaned[:34]}" if cleaned else f"Grade {grade} Math Sprint"
    return questions, topic_label, "grade-strict-engine"


@app.route("/")
def index():
    return render_template("index.html")


@app.post("/api/generate")
def api_generate():
    data = request.get_json(force=True, silent=True) or {}
    prompt = str(data.get("prompt", "")).strip()
    grade = _clamp_grade(data.get("grade", 8))

    allowed, error_msg = _check_grade_topic_compatibility(prompt, grade)
    if not allowed:
        return jsonify({
            "error": error_msg,
            "grade": grade,
            "prompt": prompt
        }), 400

    count = int(data.get("count", 5))
    count = max(1, min(20, count))
    timed = bool(data.get("timed", True))
    minutes = int(data.get("minutes", 15))
    minutes = max(1, min(120, minutes))

    questions, topic_label, engine = generate_questions(prompt, count, grade)

    for idx, q in enumerate(questions):
        q["number"] = idx + 1
        q["grade"] = grade

    return jsonify({
        "topic": topic_label,
        "engine": engine,
        "grade": grade,
        "prompt": prompt,
        "timed": timed,
        "minutes": minutes,
        "questions": questions
    })


@app.post("/api/grade")
def api_grade():
    data = request.get_json(force=True, silent=True) or {}
    questions = data.get("questions", [])
    answers = data.get("answers", {})

    results = []
    correct_count = 0
    for q in questions:
        qid = str(q.get("id", q.get("number")))
        user_ans = answers.get(qid)
        correct_ans = q.get("answer")
        is_correct = (user_ans is not None) and (user_ans == correct_ans)
        if is_correct:
            correct_count += 1
        results.append({
            "id": qid,
            "number": q.get("number"),
            "topic": q.get("topic"),
            "prompt": q.get("prompt"),
            "userAnswer": user_ans if user_ans is not None else "Unanswered",
            "correctAnswer": correct_ans,
            "isCorrect": is_correct,
            "steps": q.get("steps", [])
        })

    total = len(questions)
    pct = round((correct_count / total) * 100, 1) if total else 0.0
    return jsonify({
        "score": correct_count,
        "total": total,
        "percentage": pct,
        "results": results
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
