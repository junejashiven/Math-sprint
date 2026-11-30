import json
import os
import random
import urllib.error
import urllib.request
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

GEMINI_MODELS = ("gemini-2.5-flash", "gemini-2.0-flash")


def _extract_json_array(raw_text: str):
    """Parse a JSON array of question dicts even if wrapped in markdown fences."""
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


def _normalize_ai_questions(raw_list, count: int, difficulty: str, fallback_topic: str):
    """Validate and normalize AI-generated questions while preserving variety."""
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
        # Ensure 4 distinct-looking options if model returned fewer
        filler_candidates = ["None of the above", "Cannot be determined", "0", "1"]
        for fc in filler_candidates:
            if len(clean_opts) >= 4:
                break
            if fc not in clean_opts:
                clean_opts.append(fc)
        clean_opts = clean_opts[:4]
        random.shuffle(clean_opts)

        steps = item.get("steps", [])
        if not isinstance(steps, list) or not steps:
            steps = [f"Evaluate the prompt carefully to find {answer}."]
        else:
            steps = [str(s).strip() for s in steps if str(s).strip()]

        normalized.append({
            "id": f"ai-q-{idx + 1}-{random.randint(1000, 9999)}",
            "topic": str(item.get("topic") or fallback_topic).strip(),
            "difficulty": difficulty,
            "prompt": prompt_q,
            "options": clean_opts,
            "answer": answer,
            "hint": str(item.get("hint") or "Break the problem down into smaller steps.").strip(),
            "steps": steps,
            "source": "ai"
        })
    return normalized


def try_generate_with_gemini(user_prompt: str, count: int, difficulty: str):
    """Call Gemini REST API when GEMINI_API_KEY is configured in environment."""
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
                "options": {
                    "type": "ARRAY",
                    "items": {"type": "STRING"}
                },
                "answer": {"type": "STRING"},
                "hint": {"type": "STRING"},
                "steps": {
                    "type": "ARRAY",
                    "items": {"type": "STRING"}
                }
            },
            "required": ["topic", "prompt", "options", "answer", "hint", "steps"]
        }
    }

    system_instruction = (
        "You are a math competition question generator. "
        "Generate completely fresh, randomized multiple-choice math questions tailored strictly to the user's prompt. "
        "Never repeat earlier numbers or templates when a new prompt or new generation request arrives. "
        "Use LaTeX math notation wrapped in single dollar signs like $x^2$ when helpful. "
        "Each question must have exactly 4 options, and 'answer' must match one option verbatim."
    )

    user_message = (
        f"User prompt / topic / examples: {user_prompt}\n"
        f"Difficulty: {difficulty}\n"
        f"Number of distinct questions needed: {count}\n"
        f"Randomization seed: {seed}\n"
        "Create unique, varied math questions matching this exact prompt."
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
            with urllib.request.urlopen(req, timeout=18) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            candidates = body.get("candidates") or []
            if not candidates:
                continue
            parts = ((candidates[0].get("content") or {}).get("parts")) or []
            text_out = "".join(p.get("text", "") for p in parts if isinstance(p, dict))
            raw_questions = _extract_json_array(text_out)
            normalized = _normalize_ai_questions(
                raw_questions, count=count, difficulty=difficulty, fallback_topic=user_prompt
            )
            if len(normalized) == count:
                return normalized, f"AI: {user_prompt.strip()[:48]}"
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError, KeyError):
            continue

    return None, None


def _random_distractors(correct_val: int, count: int = 3):
    """Create distinct numeric distractors around a target integer."""
    offsets = [-12, -7, -5, -3, -2, 2, 3, 5, 7, 12, 18]
    random.shuffle(offsets)
    distractors = []
    for off in offsets:
        cand = correct_val + off
        if cand != correct_val and cand >= 0 and str(cand) not in distractors:
            distractors.append(str(cand))
        if len(distractors) == count:
            break
    fallback = correct_val + 25
    while len(distractors) < count:
        if str(fallback) not in distractors and fallback != correct_val:
            distractors.append(str(fallback))
        fallback += 6
    return distractors


def generate_dynamic_topic_questions(user_prompt: str, count: int, difficulty: str):
    """Generate varied, randomized questions dynamically from whatever prompt the user enters."""
    cleaned = (user_prompt or "").strip()
    lower = cleaned.lower()
    span = 1 if difficulty == "Foundation" else (2 if difficulty == "Competition" else 3)

    # 1. Patterns & Sequences
    if any(k in lower for k in ("pattern", "sequence", "series", "next term", "fibonacci", "geometric")):
        questions = []
        for i in range(count):
            mode = i % 4
            if mode == 0:
                # Randomized arithmetic pattern
                d = random.randint(3 * span, 9 * span + 4)
                a1 = random.randint(4, 35)
                seq = [a1 + k * d for k in range(4)]
                ans = a1 + 4 * d
                opts = [str(ans)] + _random_distractors(ans)
                random.shuffle(opts)
                questions.append({
                    "id": f"pat-arith-{i}-{random.randint(100,999)}",
                    "topic": "Patterns — Constant Difference",
                    "difficulty": difficulty,
                    "prompt": f"Find the next term in the pattern: ${', '.join(map(str, seq))}, \dots$",
                    "options": opts,
                    "answer": str(ans),
                    "hint": "Subtract consecutive terms to see if a constant value is added each step.",
                    "steps": [
                        f"Common difference: ${seq[1]} - {seq[0]} = {d}$.",
                        f"Add ${d}$ to the last term: ${seq[-1]} + {d} = {ans}$."
                    ],
                    "source": "dynamic-prompt"
                })
            elif mode == 1:
                # Randomized geometric pattern
                r = random.randint(2, 4)
                a1 = random.randint(1, 5 * span)
                seq = [a1 * (r ** k) for k in range(4)]
                ans = a1 * (r ** 4)
                opts = [str(ans)] + _random_distractors(ans)
                random.shuffle(opts)
                questions.append({
                    "id": f"pat-geo-{i}-{random.randint(100,999)}",
                    "topic": "Patterns — Geometric Growth",
                    "difficulty": difficulty,
                    "prompt": f"What number comes next in the pattern: ${', '.join(map(str, seq))}, \dots$?",
                    "options": opts,
                    "answer": str(ans),
                    "hint": "Check if each term is multiplied by a fixed ratio.",
                    "steps": [
                        f"Ratio between terms: ${seq[1]} \div {seq[0]} = {r}$.",
                        f"Multiply the final term by ${r}$: ${seq[-1]} \times {r} = {ans}$."
                    ],
                    "source": "dynamic-prompt"
                })
            elif mode == 2:
                # Randomized alternating two-stream pattern
                s1, step1 = random.randint(2, 15), random.randint(3, 8)
                s2, step2 = random.randint(60, 120), random.randint(3, 9)
                seq = []
                for k in range(3):
                    seq.append(s1 + k * step1)
                    seq.append(s2 - k * step2)
                ans = s1 + 3 * step1
                opts = [str(ans)] + _random_distractors(ans)
                random.shuffle(opts)
                questions.append({
                    "id": f"pat-alt-{i}-{random.randint(100,999)}",
                    "topic": "Patterns — Alternating Streams",
                    "difficulty": difficulty,
                    "prompt": f"Find the next term in the alternating pattern: ${', '.join(map(str, seq))}, \dots$",
                    "options": opts,
                    "answer": str(ans),
                    "hint": "Separate the 1st, 3rd, and 5th numbers from the 2nd, 4th, and 6th numbers.",
                    "steps": [
                        f"Odd-position terms (${seq[0]}, {seq[2]}, {seq[4]}$) increase by $+{step1}$.",
                        f"Even-position terms (${seq[1]}, {seq[3]}, {seq[5]}$) decrease by ${step2}$.",
                        f"Next term continues the odd stream: ${seq[4]} + {step1} = {ans}$."
                    ],
                    "source": "dynamic-prompt"
                })
            else:
                # Randomized Fibonacci-style recurrence
                f1 = random.randint(1, 6)
                f2 = random.randint(2, 8 * span)
                seq = [f1, f2]
                for _ in range(3):
                    seq.append(seq[-1] + seq[-2])
                ans = seq[-1] + seq[-2]
                opts = [str(ans)] + _random_distractors(ans)
                random.shuffle(opts)
                questions.append({
                    "id": f"pat-fib-{i}-{random.randint(100,999)}",
                    "topic": "Patterns — Sum of Previous Two",
                    "difficulty": difficulty,
                    "prompt": f"Determine the next term in the pattern: ${', '.join(map(str, seq))}, \dots$",
                    "options": opts,
                    "answer": str(ans),
                    "hint": "Try adding two adjacent terms to see if they produce the following term.",
                    "steps": [
                        f"Each term equals the sum of the two terms before it (e.g., ${seq[-3]} + {seq[-2]} = {seq[-1]}$).",
                        f"Next term: ${seq[-2]} + {seq[-1]} = {ans}$."
                    ],
                    "source": "dynamic-prompt"
                })
        return questions, f"Patterns ({cleaned[:36]})"

    # 2. Fractions, Decimals & Percentages
    if any(k in lower for k in ("fraction", "percent", "percentage", "decimal", "ratio", "proportion")):
        questions = []
        for i in range(count):
            pct = random.choice([15, 20, 25, 30, 40, 60, 75]) * (1 if difficulty == "Foundation" else random.choice([1, 2]))
            if pct > 95:
                pct = 35
            base = random.randint(40, 240 * span)
            # Make sure clean integer answer when possible
            step_unit = 100 // math.gcd(pct, 100)
            base = ((base + step_unit - 1) // step_unit) * step_unit
            ans = (pct * base) // 100
            opts = [str(ans)] + _random_distractors(ans)
            random.shuffle(opts)
            questions.append({
                "id": f"pct-{i}-{random.randint(100,999)}",
                "topic": f"Prompt Focus: {cleaned[:32]}",
                "difficulty": difficulty,
                "prompt": f"What is ${pct}\%$ of ${base}$?",
                "options": opts,
                "answer": str(ans),
                "hint": f"Convert ${pct}\%$ to a fraction $\frac{{{pct}}}{{100}}$ and multiply by ${base}$.",
                "steps": [
                    f"$\frac{{{pct}}}{{100}} \times {base} = {ans}$."
                ],
                "source": "dynamic-prompt"
            })
        return questions, f"Prompt Topic: {cleaned[:36]}"

    # 3. General prompt-driven math generator (customizes topic label & fresh values every single time)
    questions = []
    for i in range(count):
        kind = i % 3
        if kind == 0:
            a = random.randint(2, 6 * span)
            x_sol = random.randint(4, 18 * span)
            b = random.randint(5, 30 * span)
            total = a * x_sol + b
            opts = [str(x_sol)] + _random_distractors(x_sol)
            random.shuffle(opts)
            questions.append({
                "id": f"dyn-eq-{i}-{random.randint(100,999)}",
                "topic": f"Prompt: {cleaned[:32]}",
                "difficulty": difficulty,
                "prompt": f"In a problem set on **{cleaned}**, if ${a}n + {b} = {total}$, what is the value of $n$?",
                "options": opts,
                "answer": str(x_sol),
                "hint": f"Subtract ${b}$ from ${total}$ first, then divide by ${a}$.",
                "steps": [
                    f"${a}n = {total} - {b} = {total - b}$.",
                    f"$n = \frac{{{total - b}}}{{{a}}} = {x_sol}$."
                ],
                "source": "dynamic-prompt"
            })
        elif kind == 1:
            start_val = random.randint(10, 80 * span)
            inc = random.randint(4, 19 * span)
            steps_n = random.randint(6, 15 * span)
            ans = start_val + inc * steps_n
            opts = [str(ans)] + _random_distractors(ans)
            random.shuffle(opts)
            questions.append({
                "id": f"dyn-lin-{i}-{random.randint(100,999)}",
                "topic": f"Prompt: {cleaned[:32]}",
                "difficulty": difficulty,
                "prompt": f"For a **{cleaned}** drill starting at ${start_val}$ and increasing by ${inc}$ per step, what is the value after ${steps_n}$ steps?",
                "options": opts,
                "answer": str(ans),
                "hint": f"Multiply the step size ${inc}$ by ${steps_n}$ and add the starting value ${start_val}$.",
                "steps": [
                    f"Total increase: ${inc} \times {steps_n} = {inc * steps_n}$.",
                    f"Final value: ${start_val} + {inc * steps_n} = {ans}$."
                ],
                "source": "dynamic-prompt"
            })
        else:
            m = random.randint(3, 12 * span)
            k = random.randint(2, 9 * span)
            rem = random.randint(1, m - 1)
            ans = m * k + rem
            opts = [str(ans)] + _random_distractors(ans)
            random.shuffle(opts)
            questions.append({
                "id": f"dyn-div-{i}-{random.randint(100,999)}",
                "topic": f"Prompt: {cleaned[:32]}",
                "difficulty": difficulty,
                "prompt": f"In a **{cleaned}** challenge, a positive integer divided by ${m}$ gives a quotient of ${k}$ and a remainder of ${rem}$. What is the integer?",
                "options": opts,
                "answer": str(ans),
                "hint": "Use Dividend = Divisor × Quotient + Remainder.",
                "steps": [
                    f"Integer $= {m} \times {k} + {rem} = {m * k} + {rem} = {ans}$."
                ],
                "source": "dynamic-prompt"
            })
    return questions, f"Prompt: {cleaned[:36]}"


@app.route("/")
def index():
    return render_template("index.html")


@app.post("/api/generate")
def api_generate():
    data = request.get_json(force=True, silent=True) or {}
    prompt = str(data.get("prompt", "")).strip() or "mixed math patterns"
    count = int(data.get("count", 5))
    count = max(1, min(20, count))
    timed = bool(data.get("timed", True))
    minutes = int(data.get("minutes", 15))
    minutes = max(1, min(120, minutes))
    difficulty = str(data.get("difficulty", "Competition"))

    ai_questions, ai_topic = try_generate_with_gemini(prompt, count, difficulty)
    if ai_questions:
        questions = ai_questions
        detected_topic = ai_topic
        engine = "gemini"
    else:
        questions, detected_topic = generate_dynamic_topic_questions(prompt, count, difficulty)
        engine = "dynamic-prompt"

    for idx, q in enumerate(questions):
        q["number"] = idx + 1

    return jsonify({
        "topic": detected_topic,
        "engine": engine,
        "prompt": prompt,
        "timed": timed,
        "minutes": minutes,
        "difficulty": difficulty,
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
