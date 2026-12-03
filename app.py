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
    "probability",
    "combinatorics",
    "matrix",
    "matrices",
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
                return False, (
                    f"Cannot generate a sprint for Grade {grade} on '{prompt_text.strip()}'. "
                    "Topics like calculus, algebra, trigonometry, and pre-algebra are reserved for upper grades."
                )
    return True, None


def _random_distractors(correct_val, count=3, min_val=-1000):
    offsets = [-15, -10, -7, -5, -4, -3, -2, -1, 1, 2, 3, 4, 5, 7, 10, 15, 20]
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


def _extract_json_array(raw_text: str):
    text = (raw_text or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    parsed = json.loads(text)
    if isinstance(parsed, dict) and isinstance(parsed.get("questions"), list):
        return parsed["questions"]
    if isinstance(parsed, list):
        return parsed
    raise ValueError("Expected JSON list or object with 'questions'")


def _normalize_ai_questions(raw_list, count: int, grade: int, fallback_topic: str):
    normalized = []
    for idx, item in enumerate(raw_list):
        if len(normalized) >= count:
            break
        if not isinstance(item, dict):
            continue
        prompt_q = str(item.get("prompt", "")).strip()
        answer = str(item.get("answer", "")).strip()
        options = item.get("options", [])
        if not isinstance(options, list):
            options = []
        clean_opts = [str(o).strip() for o in options if str(o).strip()]
        if not prompt_q or not answer:
            continue
        if answer not in clean_opts:
            clean_opts.insert(0, answer)
        fillers = ["None of the above", "Cannot be determined", "0", "1"]
        for fc in fillers:
            if len(clean_opts) >= 4:
                break
            if fc not in clean_opts:
                clean_opts.append(fc)
        clean_opts = clean_opts[:4]
        random.shuffle(clean_opts)

        steps = item.get("steps", [])
        if not isinstance(steps, list) or not steps:
            steps = [f"Solve step-by-step using Grade {grade} techniques to obtain {answer}."]
        else:
            steps = [str(s).strip() for s in steps if str(s).strip()]

        normalized.append({
            "id": f"ai-g{grade}-{idx + 1}-{random.randint(1000, 9999)}",
            "topic": str(item.get("topic") or fallback_topic).strip(),
            "grade": grade,
            "prompt": prompt_q,
            "options": clean_opts,
            "answer": answer,
            "hint": str(item.get("hint") or f"Set up the equations carefully using Grade {grade} methods.").strip(),
            "steps": steps,
            "source": "ai"
        })
    return normalized


def try_generate_with_gemini(user_prompt: str, count: int, grade: int):
api_key = (os.environ.get("GEMINI_API_KEY") or "").strip()
        if not api_key:
        return None, None

    seed = random.randint(100000, 999999)
    schema = {
        "type": "ARRAY",
        "items": {
            "type": "OBJECT",
            "properties": {
                "topic": {"type": "STRING"},
                "prompt": {"type": "STRING"},
                "options": {"type": "ARRAY", "items": {"type": "STRING"}},
                "answer": {"type": "STRING"},
                "hint": {"type": "STRING"},
                "steps": {"type": "ARRAY", "items": {"type": "STRING"}}
            },
            "required": ["topic", "prompt", "options", "answer", "hint", "steps"]
        }
    }

    system_instruction = (
        f"You are an expert math competition and curriculum problem author writing for Grade {grade} (strictly capped at Grade 12). "
        f"The user requested exactly {count} questions, and the prompt/topics specified are: '{user_prompt}'. "
        "CRITICAL REQUIREMENT: If the user specified multiple topics or operations (e.g. addition, subtraction, and multiplication), "
        "you MUST distribute the generated questions across ALL requested topics proportionately so that every mentioned topic is covered. "
        "Never just choose one topic if multiple are requested. "
        "Generate rich, multi-step, thought-provoking problems—NEVER trivial single-step recall when the topic allows deeper reasoning. "
        "Use valid LaTeX wrapped in single dollar signs like $\\frac{1}{2}$ or $\\sin(30^\\circ)$. "
        "Each item must have exactly 4 distinct options and 'answer' must match one option verbatim."
    )

    user_message = (
        f"Grade Level: Grade {grade} (Grades 1-12 scale)\n"
        f"User Prompt / Topics: {user_prompt}\n"
        f"Exact Number of Questions Required: {count}\n"
        f"Random Seed: {seed}\n"
        "Ensure all requested topics/subtopics are covered across the generated questions."
    )

    payload = {
        "system_instruction": {"parts": [{"text": system_instruction}]},
        "contents": [{"role": "user", "parts": [{"text": user_message}]}],
        "generationConfig": {
            "temperature": 1.15,
            "responseMimeType": "application/json",
            "responseSchema": schema
        }
    }

    encoded = json.dumps(payload).encode("utf-8")
    for model in GEMINI_MODELS:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={api_key}"
        )
        req = urllib.request.Request(
            url,
            data=encoded,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            candidates = body.get("candidates") or []
            if not candidates:
                continue
            parts = ((candidates[0].get("content") or {}).get("parts")) or []
            text_out = "".join(p.get("text", "") for p in parts if isinstance(p, dict))
            raw_questions = _extract_json_array(text_out)
            normalized = _normalize_ai_questions(
                raw_questions, count=count, grade=grade, fallback_topic=user_prompt
            )
            if len(normalized) >= count:
                return normalized[:count], f"Grade {grade} · {user_prompt.strip()[:36]}"
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError, KeyError):
            continue

    return None, None


# --- FALLBACK GENERATORS (Multi-Topic & Grades 1-12) ---

def _q_grade_1(idx: int):
    choice = idx % 3
    if choice == 0:
        a = random.randint(4, 12)
        b = random.randint(3, 9)
        ans = a + b
        opts = [str(ans)] + _random_distractors(ans, min_val=1)
        random.shuffle(opts)
        return {
            "id": f"g1-add-{idx}-{random.randint(100,999)}",
            "topic": "Grade 1 · Addition",
            "grade": 1,
            "prompt": f"Maya has ${a}$ red marbles and finds ${b}$ blue marbles. How many marbles does Maya have altogether?",
            "options": opts,
            "answer": str(ans),
            "hint": f"Add ${a}$ and ${b}$ together.",
            "steps": [f"${a} + {b} = {ans}$ marbles."]
        }
    elif choice == 1:
        a = random.randint(11, 19)
        b = random.randint(3, 8)
        ans = a - b
        opts = [str(ans)] + _random_distractors(ans, min_val=1)
        random.shuffle(opts)
        return {
            "id": f"g1-sub-{idx}-{random.randint(100,999)}",
            "topic": "Grade 1 · Subtraction",
            "grade": 1,
            "prompt": f"There are ${a}$ birds sitting on a fence and ${b}$ fly away. How many birds are left?",
            "options": opts,
            "answer": str(ans),
            "hint": f"Subtract ${b}$ from ${a}$.",
            "steps": [f"${a} - {b} = {ans}$ birds."]
        }
    else:
        a = random.randint(2, 5)
        b = random.randint(2, 4)
        ans = a * b
        opts = [str(ans)] + _random_distractors(ans, min_val=1)
        random.shuffle(opts)
        return {
            "id": f"g1-mul-{idx}-{random.randint(100,999)}",
            "topic": "Grade 1 · Multiplication",
            "grade": 1,
            "prompt": f"There are ${a}$ baskets with ${b}$ apples in each basket. How many apples are there in total?",
            "options": opts,
            "answer": str(ans),
            "hint": f"Multiply ${a}$ by ${b}$.",
            "steps": [f"${a} \\times {b} = {ans}$ apples."]
        }


def _q_grade_2(idx: int):
    choice = idx % 3
    if choice == 0:
        start = random.randint(32, 78)
        sub = random.randint(12, 27)
        ans = start - sub
        opts = [str(ans)] + _random_distractors(ans, min_val=1)
        random.shuffle(opts)
        return {
            "id": f"g2-sub-{idx}-{random.randint(100,999)}",
            "topic": "Grade 2 · Subtraction",
            "grade": 2,
            "prompt": f"A library shelf had ${start}$ books in the morning. Students borrowed ${sub}$ books. How many books are on the shelf now?",
            "options": opts,
            "answer": str(ans),
            "hint": f"Subtract ${sub}$ from ${start}$.",
            "steps": [f"${start} - {sub} = {ans}$ books."]
        }
    elif choice == 1:
        a = random.randint(15, 45)
        b = random.randint(12, 35)
        ans = a + b
        opts = [str(ans)] + _random_distractors(ans, min_val=1)
        random.shuffle(opts)
        return {
            "id": f"g2-add-{idx}-{random.randint(100,999)}",
            "topic": "Grade 2 · Addition",
            "grade": 2,
            "prompt": f"Sam collected ${a}$ seashells on Saturday and ${b}$ seashells on Sunday. How many seashells did Sam collect in total?",
            "options": opts,
            "answer": str(ans),
            "hint": f"Add ${a}$ and ${b}$.",
            "steps": [f"${a} + {b} = {ans}$ seashells."]
        }
    else:
        r = random.randint(2, 5)
        c = random.randint(3, 8)
        ans = r * c
        opts = [str(ans)] + _random_distractors(ans, min_val=1)
        random.shuffle(opts)
        return {
            "id": f"g2-mul-{idx}-{random.randint(100,999)}",
            "topic": "Grade 2 · Multiplication",
            "grade": 2,
            "prompt": f"What is the product of ${r}$ and ${c}$?",
            "options": opts,
            "answer": str(ans),
            "hint": f"Multiply ${r}$ by ${c}$.",
            "steps": [f"${r} \\times {c} = {ans}$."]
        }


def _q_grade_3(idx: int):
    bags = random.randint(4, 9)
    per_bag = random.randint(4, 8)
    extra = random.randint(2, 7)
    ans = bags * per_bag + extra
    opts = [str(ans)] + _random_distractors(ans, min_val=5)
    random.shuffle(opts)
    return {
        "id": f"g3-mul-{idx}-{random.randint(100,999)}",
        "topic": "Grade 3 · Multiplication & Addition",
        "grade": 3,
        "prompt": f"Leo packs ${bags}$ boxes with ${per_bag}$ apples in each box, and has ${extra}$ apples left over. How many apples does Leo have in total?",
        "options": opts,
        "answer": str(ans),
        "hint": f"First multiply ${bags} \\times {per_bag}$, then add ${extra}$.",
        "steps": [
            f"Apples in boxes: ${bags} \\times {per_bag} = {bags * per_bag}$.",
            f"Add leftover apples: ${bags * per_bag} + {extra} = {ans}$."
        ]
    }


def _q_grade_4(idx: int):
    length = random.randint(8, 16)
    width = random.randint(4, 11)
    ans = 2 * (length + width)
    opts = [str(ans), str(length * width), str(length + width), str(ans + 4)]
    random.shuffle(opts)
    return {
        "id": f"g4-perim-{idx}-{random.randint(100,999)}",
        "topic": "Grade 4 · Area & Perimeter",
        "grade": 4,
        "prompt": f"A rectangular garden is ${length}\\text{{ m}}$ long and ${width}\\text{{ m}}$ wide. How many meters of fencing are needed to go all the way around its perimeter?",
        "options": opts,
        "answer": str(ans),
        "hint": "Perimeter of a rectangle is $2 \\times (\\text{length} + \\text{width})$.",
        "steps": [
            f"Add length and width: ${length} + {width} = {length + width}\\text{{ m}}$.",
            f"Double for all four sides: $2 \\times {length + width} = {ans}\\text{{ m}}$."
        ]
    }


def _q_trigonometry(grade: int, idx: int):
    return {
        "id": f"trig-elev-{grade}-{idx}-{random.randint(100,999)}",
        "topic": f"Grade {grade} · Trigonometry Word Problem",
        "grade": grade,
        "prompt": "A surveyor stands $50\\text{ m}$ away from the base of a tower. Using a clinometer held $1.8\\text{ m}$ above the ground, she measures the angle of elevation to the top of the tower as $45^\\circ$. What is the total height of the tower?",
        "options": ["$51.8\\text{ m}$", "$50\\text{ m}$", "$48.2\\text{ m}$", "$101.8\\text{ m}$"],
        "answer": "$51.8\\text{ m}$",
        "hint": "Use $\\tan(45^\\circ) = 1$ for the height above eye level, then add the eye height.",
        "steps": ["Height above eye level is $50 \\times 1 = 50\\text{ m}$. Adding $1.8\\text{ m}$ gives $51.8\\text{ m}$."]
    }


def _q_calculus(grade: int, idx: int):
    return {
        "id": f"calc-int-{grade}-{idx}-{random.randint(100,999)}",
        "topic": f"Grade {grade} · Definite Integrals",
        "grade": grade,
        "prompt": "Evaluate the definite integral $\\int_0^3 (3x^2 + 4x)\\,dx$.",
        "options": ["$45$", "$36$", "$27$", "$54$"],
        "answer": "$45$",
        "hint": "Antiderivative of $3x^2 + 4x$ is $x^3 + 2x^2$.",
        "steps": ["Evaluate $[x^3 + 2x^2]_0^3 = (27 + 18) - 0 = 45$."]
    }


def _q_algebra(grade: int, idx: int):
    return {
        "id": f"alg-sys-{grade}-{idx}-{random.randint(100,999)}",
        "topic": f"Grade {grade} · Systems Word Problem",
        "grade": grade,
        "prompt": "A school play sold $40$ tickets in total. Adult tickets cost $\$10$ each and student tickets cost $\$5$ each. If total sales were $\$310$, how many adult tickets were sold?",
        "options": ["$22$", "$18$", "$20$", "$25$"],
        "answer": "$22$",
        "hint": "Set up a system of equations for tickets and total revenue.",
        "steps": ["$10a + 5(40 - a) = 310 \\implies 5a + 200 = 310 \\implies 5a = 110 \\implies a = 22$."]
    }


def generate_questions(user_prompt: str, count: int, grade: int):
    grade = _clamp_grade(grade)
    cleaned = (user_prompt or "").strip()
    lower = cleaned.lower()

    # 1. Try Gemini AI first (with multi-topic and count instructions)
    ai_questions, ai_topic = try_generate_with_gemini(cleaned or f"Grade {grade} math", count, grade)
    if ai_questions:
        return ai_questions[:count], ai_topic, "gemini"

    # 2. Curriculum Fallback
    questions = []
    for i in range(count):
        if grade == 1:
            q = _q_grade_1(i)
        elif grade == 2:
            q = _q_grade_2(i)
        elif grade == 3:
            q = _q_grade_3(i)
        elif grade == 4:
            q = _q_grade_4(i)
        else:
            if "trig" in lower:
                q = _q_trigonometry(grade, i)
            elif "calc" in lower:
                q = _q_calculus(grade, i)
            else:
                q = _q_algebra(grade, i)

        q["number"] = i + 1
        q["grade"] = grade
        questions.append(q)

    topic_label = f"Grade {grade} · {cleaned[:36]}" if cleaned else f"Grade {grade} MathSprint"
    return questions[:count], topic_label, "curriculum-engine"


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

    # User chooses exact count freely (no rigid limits)
    try:
        count = int(data.get("count", 5))
    except (TypeError, ValueError):
        count = 5
    count = max(1, min(50, count))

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
