import datetime
import json
import math
import os
import random
import urllib.error
import urllib.request
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

GEMINI_MODELS = ("gemini-2.5-flash", "gemini-2.0-flash")


def _clamp_grade(raw_grade):
    try:
        g = int(raw_grade)
    except (TypeError, ValueError):
        g = 8
    return max(1, min(12, g))


def _random_distractors(correct_val: int, count: int = 3, min_val: int = 0):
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
            steps = [f"Apply Grade {grade} problem-solving steps to reach {answer}."]
        else:
            steps = [str(s).strip() for s in steps if str(s).strip()]

        normalized.append({
            "id": f"ai-g{grade}-{idx + 1}-{random.randint(1000, 9999)}",
            "topic": str(item.get("topic") or fallback_topic).strip(),
            "grade": grade,
            "prompt": prompt_q,
            "options": clean_opts,
            "answer": answer,
            "hint": str(item.get("hint") or f"Think carefully using Grade {grade} math rules.").strip(),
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
        f"You are a math competition question generator calibrated to Grade {grade} (strictly capped at Grade 12). "
        f"Generate completely fresh, randomized multiple-choice math questions appropriate for a Grade {grade} student. "
        "Never give Grade 8-12 algebraic/modular problems to Grade 1-3 students; scale difficulty naturally with grade level from Grade 1 up to Grade 12. "
        "If the user provides sample questions or topics (like calendar day-of-week shifts, digit counting with repetition, divisors, clock drift, sequences, or patterns), generate fresh variations of those exact problem types scaled to Grade {grade}. "
        "Use LaTeX math notation wrapped in single dollar signs like $x^2$ when helpful. "
        "Each question must have 4 options and 'answer' must match one option verbatim."
    )

    user_message = (
        f"Grade Level: Grade {grade} (out of 1-12)\n"
        f"User prompt / sample questions: {user_prompt}\n"
        f"Count: {count}\n"
        f"Seed: {seed}\n"
        "Generate fresh, varied questions now."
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
                raw_questions, count=count, grade=grade, fallback_topic=user_prompt
            )
            if len(normalized) == count:
                return normalized, f"Grade {grade} · {user_prompt.strip()[:34]}"
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError, KeyError):
            continue

    return None, None


def _q_calendar_congruence(grade: int, idx: int):
    """Leap-year / common-year calendar month matching scaled by grade."""
    if grade <= 3:
        # Simpler month day-count / calendar match question
        ans = "April"
        opts = ["April", "February", "June", "September"]
        random.shuffle(opts)
        return {
            "id": f"cal-{grade}-{idx}-{random.randint(100,999)}",
            "topic": f"Grade {grade} · Calendar & Days",
            "grade": grade,
            "prompt": "In a leap year, January has $31$ days, February has $29$ days, and March has $31$ days. That is $91$ days ($13$ full weeks) from January 1 to which month's 1st day?",
            "options": opts,
            "answer": ans,
            "hint": "Count $91$ days forward from January 1: $31 + 29 + 31 = 91$.",
            "steps": [
                "January ($31$) + February ($29$) + March ($31$) = $91$ days.",
                "$91 \div 7 = 13$ exact weeks, so April 1 falls on the same weekday as January 1."
            ]
        }
    elif grade <= 6:
        leap = idx % 2 == 0
        if leap:
            ans = "April"
            opts = ["April", "May", "July", "October"]
            desc = "a leap year (where February has $29$ days)"
            steps = [
                "Jan ($31 \equiv 3$), Feb ($29 \equiv 1$), Mar ($31 \equiv 3$) $\pmod 7$.",
                "Total shift to April 1 is $3 + 1 + 3 = 7 \equiv 0 \pmod 7$, so April matches January."
            ]
        else:
            ans = "November"
            opts = ["November", "August", "September", "December"]
            desc = "a common (non-leap) year (where February has $28$ days)"
            steps = [
                "From March 1 to November 1: Mar ($31$), Apr ($30$), May ($31$), Jun ($30$), Jul ($31$), Aug ($31$), Sep ($30$), Oct ($31$) = $245$ days.",
                "$245 \div 7 = 35$ exact weeks ($0$ remainder), so November matches March."
            ]
        random.shuffle(opts)
        return {
            "id": f"cal-{grade}-{idx}-{random.randint(100,999)}",
            "topic": f"Grade {grade} · Calendar Congruence",
            "grade": grade,
            "prompt": f"In {desc}, which later month has the exact same calendar (matching day-of-week alignment) as {'January' if leap else 'March'}?",
            "options": opts,
            "answer": ans,
            "hint": "Find a later month whose total day count from the start of the given month is a multiple of $7$.",
            "steps": steps
        }
    else:
        # Grades 7-12: leap year January -> April or common year March -> November with varied start months
        if idx % 2 == 0:
            ans = "April"
            opts = ["April", "July", "October", "February"]
            random.shuffle(opts)
            return {
                "id": f"cal-{grade}-{idx}-{random.randint(100,999)}",
                "topic": f"Grade {grade} · Modular Calendar",
                "grade": grade,
                "prompt": "In a leap year, the calendar for January is identical to the calendar of which month?",
                "options": opts,
                "answer": ans,
                "hint": "Add day shifts modulo $7$: Jan ($31 \equiv 3$), Feb ($29 \equiv 1$), Mar ($31 \equiv 3$).",
                "steps": [
                    "Cumulative day shift from Jan 1: Feb 1 is $+3$, Mar 1 is $+4$, Apr 1 is $+7 \equiv 0 \pmod 7$.",
                    "Because the weekday offset returns to $0 \pmod 7$ after $91$ days, April matches January."
                ]
            }
        else:
            ans = "November"
            opts = ["November", "October", "July", "September"]
            random.shuffle(opts)
            return {
                "id": f"cal-{grade}-{idx}-{random.randint(100,999)}",
                "topic": f"Grade {grade} · Modular Calendar",
                "grade": grade,
                "prompt": "In any common (non-leap) year, the calendar for March is identical to the calendar of which month?",
                "options": opts,
                "answer": ans,
                "hint": "Sum the days from March 1 to the 1st of candidate months and check divisibility by $7$.",
                "steps": [
                    "Days from March 1 to November 1: $31 + 30 + 31 + 30 + 31 + 31 + 30 + 31 = 245$ days.",
                    "$245 = 7 \times 35$, so November 1 has the exact same weekday as March 1."
                ]
            }


def _q_digit_combinatorics(grade: int, idx: int):
    """Digit formation with repetition scaled from Grades 1-3 up to Grades 10-12."""
    if grade <= 3:
        # Grade 1-3: 2-digit numbers using digits with repetition
        pool_digits = [1, 2, 4, 5]
        even_digits = [2, 4]
        ans = len(pool_digits) * len(even_digits)  # 4 * 2 = 8
        opts = [str(ans)] + _random_distractors(ans, min_val=1)
        random.shuffle(opts)
        return {
            "id": f"dig-{grade}-{idx}-{random.randint(100,999)}",
            "topic": f"Grade {grade} · Counting Numbers",
            "grade": grade,
            "prompt": "If digits may be repeated, how many two-digit even numbers can be made using the digits $1, 2, 4,$ and $5$?",
            "options": opts,
            "answer": str(ans),
            "hint": "The last digit must be even ($2$ or $4$), and the first digit can be any of the $4$ digits.",
            "steps": [
                "First digit choices: $4$ ($1, 2, 4, 5$).",
                "Last digit choices for an even number: $2$ ($2, 4$).",
                "Total two-digit even numbers: $4 \times 2 = 8$."
            ]
        }
    elif grade <= 6:
        # Two-digit odd natural numbers using 0, 3, 5, 6, 8 with repetition:
        # First digit (tens): 4 choices (3, 5, 6, 8 — cannot be 0). Last digit (units): 2 choices (3, 5).
        # Total = 4 * 2 = 8.
        ans = 8
        opts = ["8", "10", "6", "15"]
        random.shuffle(opts)
        return {
            "id": f"dig-{grade}-{idx}-{random.randint(100,999)}",
            "topic": f"Grade {grade} · Digit Place Value",
            "grade": grade,
            "prompt": "If digits may be repeated, how many two-digit odd natural numbers can be formed using the digits $0, 3, 5, 6,$ and $8$?",
            "options": opts,
            "answer": "8",
            "hint": "A two-digit number cannot start with $0$, and an odd number must end in $3$ or $5$.",
            "steps": [
                "Tens digit can be $3, 5, 6,$ or $8$ ($4$ choices; $0$ cannot lead a two-digit number).",
                "Units digit must be odd: $3$ or $5$ ($2$ choices).",
                "Total $= 4 \times 2 = 8$."
            ]
        }
    elif grade <= 9:
        # Three-digit odd numbers using 1, 3, 4, 6, 7, 9 with repetition:
        # Hundreds: 6, Tens: 6, Units (odd: 1,3,7,9): 4 -> 6 * 6 * 4 = 144
        ans = 6 * 6 * 4
        opts = [str(ans)] + _random_distractors(ans, min_val=10)
        random.shuffle(opts)
        return {
            "id": f"dig-{grade}-{idx}-{random.randint(100,999)}",
            "topic": f"Grade {grade} · Combinatorics",
            "grade": grade,
            "prompt": "If digits may be repeated, how many three-digit odd natural numbers can be formed using the digits $1, 3, 4, 6, 7,$ and $9$?",
            "options": opts,
            "answer": str(ans),
            "hint": "Multiply the choices for the hundreds place, tens place, and odd units place.",
            "steps": [
                "Hundreds digit: $6$ choices; tens digit: $6$ choices.",
                "Units digit must be odd ($1, 3, 7, 9$): $4$ choices.",
                "Total $= 6 \times 6 \times 4 = 144$."
            ]
        }
    else:
        # Grade 10-12: 4-digit even numbers using 0, 2, 3, 5, 8 with repetition:
        # Thousands: 4 (2,3,5,8), Hundreds: 5, Tens: 5, Units (even: 0,2,8): 3 -> 4 * 5 * 5 * 3 = 300
        ans = 4 * 5 * 5 * 3
        opts = [str(ans)] + _random_distractors(ans, min_val=50)
        random.shuffle(opts)
        return {
            "id": f"dig-{grade}-{idx}-{random.randint(100,999)}",
            "topic": f"Grade {grade} · Counting Principles",
            "grade": grade,
            "prompt": "If digits may be repeated, how many four-digit even natural numbers can be formed using the digits $0, 2, 3, 5,$ and $8$?",
            "options": opts,
            "answer": str(ans),
            "hint": "Keep leading zero out of the thousands place and restrict the units digit to $0, 2,$ or $8$.",
            "steps": [
                "Thousands digit: $4$ choices ($2, 3, 5, 8$); hundreds and tens digits: $5$ choices each.",
                "Units digit even ($0, 2, 8$): $3$ choices.",
                "Total $= 4 \times 5 \times 5 \times 3 = 300$."
            ]
        }


def _q_patterns_by_grade(grade: int, idx: int):
    """Pattern questions scaled smoothly from Grade 1 up to Grade 12 (never 2n + 963 for Grade 1!)."""
    if grade <= 2:
        step = random.choice([1, 2, 5])
        start = random.randint(2, 10)
        seq = [start + k * step for k in range(4)]
        ans = start + 4 * step
        opts = [str(ans)] + _random_distractors(ans, min_val=1)
        random.shuffle(opts)
        return {
            "id": f"pat-{grade}-{idx}-{random.randint(100,999)}",
            "topic": f"Grade {grade} · Number Patterns",
            "grade": grade,
            "prompt": f"What number comes next in the pattern: ${', '.join(map(str, seq))}, \dots$?",
            "options": opts,
            "answer": str(ans),
            "hint": f"Count forward by adding ${step}$ each time.",
            "steps": [
                f"Each step adds ${step}$: ${seq[-1]} + {step} = {ans}$."
            ]
        }
    elif grade <= 5:
        r = random.choice([2, 3])
        a1 = random.randint(2, 5)
        seq = [a1 * (r ** k) for k in range(4)]
        ans = a1 * (r ** 4)
        opts = [str(ans)] + _random_distractors(ans, min_val=1)
        random.shuffle(opts)
        return {
            "id": f"pat-{grade}-{idx}-{random.randint(100,999)}",
            "topic": f"Grade {grade} · Multiplicative Patterns",
            "grade": grade,
            "prompt": f"Find the next term in the pattern: ${', '.join(map(str, seq))}, \dots$",
            "options": opts,
            "answer": str(ans),
            "hint": f"Multiply the last number by ${r}$.",
            "steps": [
                f"Each term is multiplied by ${r}$.",
                f"Next term: ${seq[-1]} \times {r} = {ans}$."
            ]
        }
    elif grade <= 8:
        # Grades 6-8: arithmetic sequence term count or alternating rule
        d = random.choice([13, 17, 19, 23])
        a1 = random.randint(18, 45)
        n_terms = random.randint(35, 65)
        an = a1 + (n_terms - 1) * d
        opts = [str(n_terms)] + _random_distractors(n_terms, min_val=5)
        random.shuffle(opts)
        return {
            "id": f"pat-{grade}-{idx}-{random.randint(100,999)}",
            "topic": f"Grade {grade} · Arithmetic Sequences",
            "grade": grade,
            "prompt": f"How many terms are in the arithmetic sequence ${a1}, {a1 + d}, {a1 + 2*d}, \dots, {an}$?",
            "options": opts,
            "answer": str(n_terms),
            "hint": "Use $n = \frac{\text{last} - \text{first}}{\text{difference}} + 1$.",
            "steps": [
                f"Common difference $d = {d}$.",
                f"$n = \frac{{{an} - {a1}}}{{{d}}} + 1 = {n_terms}$."
            ]
        }
    else:
        # Grades 9-12: quadratic / recursive pattern
        f1, f2 = random.randint(2, 5), random.randint(3, 7)
        seq = [f1, f2]
        for _ in range(3):
            seq.append(seq[-1] + seq[-2])
        ans = seq[-1] + seq[-2]
        opts = [str(ans)] + _random_distractors(ans, min_val=5)
        random.shuffle(opts)
        return {
            "id": f"pat-{grade}-{idx}-{random.randint(100,999)}",
            "topic": f"Grade {grade} · Recursive Sequences",
            "grade": grade,
            "prompt": f"Each term after the second in ${', '.join(map(str, seq))}, \dots$ equals the sum of the two preceding terms. What is the next term?",
            "options": opts,
            "answer": str(ans),
            "hint": "Add the last two shown numbers together.",
            "steps": [
                f"Next term $= {seq[-2]} + {seq[-1]} = {ans}$."
            ]
        }


def _q_grade_core(grade: int, idx: int):
    """Core grade-calibrated question generator covering Grades 1 to 12."""
    if grade == 1:
        a = random.randint(4, 12)
        b = random.randint(3, 9)
        ans = a + b
        opts = [str(ans)] + _random_distractors(ans, min_val=1)
        random.shuffle(opts)
        return {
            "id": f"g1-{idx}-{random.randint(100,999)}",
            "topic": "Grade 1 · Addition",
            "grade": grade,
            "prompt": f"Sam has ${a}$ stickers and gets ${b}$ more stickers. How many stickers does Sam have in all?",
            "options": opts,
            "answer": str(ans),
            "hint": f"Start at ${a}$ and count up ${b}$.",
            "steps": [f"${a} + {b} = {ans}$ stickers."]
        }
    elif grade == 2:
        start = random.randint(25, 65)
        sub = random.randint(8, 19)
        ans = start - sub
        opts = [str(ans)] + _random_distractors(ans, min_val=1)
        random.shuffle(opts)
        return {
            "id": f"g2-{idx}-{random.randint(100,999)}",
            "topic": "Grade 2 · Two-Digit Subtraction",
            "grade": grade,
            "prompt": f"There are ${start}$ apples in a basket and ${sub}$ are used for pie. How many apples remain?",
            "options": opts,
            "answer": str(ans),
            "hint": f"Subtract ${sub}$ from ${start}$.",
            "steps": [f"${start} - {sub} = {ans}$ apples."]
        }
    elif grade == 3:
        rows = random.randint(4, 9)
        cols = random.randint(3, 8)
        ans = rows * cols
        opts = [str(ans)] + _random_distractors(ans, min_val=1)
        random.shuffle(opts)
        return {
            "id": f"g3-{idx}-{random.randint(100,999)}",
            "topic": "Grade 3 · Multiplication",
            "grade": grade,
            "prompt": f"A bookshelf has ${rows}$ shelves with ${cols}$ books on each shelf. How many books are on the shelf in total?",
            "options": opts,
            "answer": str(ans),
            "hint": f"Multiply ${rows} \times {cols}$.",
            "steps": [f"${rows} \times {cols} = {ans}$ books."]
        }
    elif grade <= 5:
        pct = random.choice([10, 20, 25, 50])
        base = random.choice([40, 60, 80, 120, 200])
        ans = (pct * base) // 100
        opts = [str(ans)] + _random_distractors(ans, min_val=1)
        random.shuffle(opts)
        return {
            "id": f"g{grade}-{idx}-{random.randint(100,999)}",
            "topic": f"Grade {grade} · Percentages & Fractions",
            "grade": grade,
            "prompt": f"What is ${pct}\%$ of ${base}$?",
            "options": opts,
            "answer": str(ans),
            "hint": f"${pct}\%$ means $\frac{{{pct}}}{{100}}$.",
            "steps": [f"$\frac{{{pct}}}{{100}} \times {base} = {ans}$."]
        }
    elif grade <= 8:
        # Divisors / linear equation scaled to middle school
        m = random.randint(3, 7)
        x_val = random.randint(5, 16)
        b = random.randint(6, 24)
        rhs = m * x_val + b
        opts = [str(x_val)] + _random_distractors(x_val, min_val=1)
        random.shuffle(opts)
        return {
            "id": f"g{grade}-{idx}-{random.randint(100,999)}",
            "topic": f"Grade {grade} · Linear Equations",
            "grade": grade,
            "prompt": f"Solve for $n$: ${m}n + {b} = {rhs}$.",
            "options": opts,
            "answer": str(x_val),
            "hint": f"Subtract ${b}$ from both sides first, then divide by ${m}$.",
            "steps": [
                f"${m}n = {rhs} - {b} = {rhs - b}$.",
                f"$n = \frac{{{rhs - b}}}{{{m}}} = {x_val}$."
            ]
        }
    else:
        # Grades 9-12: quadratic root or base / modular arithmetic
        r1 = random.randint(2, 7)
        r2 = random.randint(r1 + 1, r1 + 6)
        # (x - r1)(x - r2) = x^2 - (r1+r2)x + r1*r2 = 0 -> positive sum of roots = r1 + r2
        ans = r1 + r2
        opts = [str(ans)] + _random_distractors(ans, min_val=2)
        random.shuffle(opts)
        return {
            "id": f"g{grade}-{idx}-{random.randint(100,999)}",
            "topic": f"Grade {grade} · Quadratics & Roots",
            "grade": grade,
            "prompt": f"If $(x - {r1})(x - {r2}) = 0$, what is the sum of the two solutions for $x$?",
            "options": opts,
            "answer": str(ans),
            "hint": "Find each root where a factor equals zero, then add them.",
            "steps": [
                f"The solutions are $x = {r1}$ and $x = {r2}$.",
                f"Sum of solutions: ${r1} + {r2} = {ans}$."
            ]
        }


def generate_questions(user_prompt: str, count: int, grade: int):
    grade = _clamp_grade(grade)
    cleaned = (user_prompt or "").strip()
    lower = cleaned.lower()

    questions = []
    for i in range(count):
        if any(w in lower for w in ("leap", "calendar", "january", "march", "month")):
            q = _q_calendar_congruence(grade, i)
        elif any(w in lower for w in ("digit", "odd", "even", "repeated", "two-digit", "three-digit")):
            q = _q_digit_combinatorics(grade, i)
        elif any(w in lower for w in ("pattern", "patterns", "sequence", "next")):
            q = _q_patterns_by_grade(grade, i)
        else:
            # Mix sample-style prompt topics calibrated strictly to grade
            rotator = i % 3
            if rotator == 0:
                q = _q_calendar_congruence(grade, i)
            elif rotator == 1:
                q = _q_digit_combinatorics(grade, i)
            else:
                q = _q_patterns_by_grade(grade, i) if grade >= 2 else _q_grade_core(grade, i)

        q["number"] = i + 1
        questions.append(q)

    topic_label = f"Grade {grade} · {cleaned[:34]}" if cleaned else f"Grade {grade} Math Sprint"
    return questions, topic_label, "grade-prompt-engine"


@app.route("/")
def index():
    return render_template("index.html")


@app.post("/api/generate")
def api_generate():
    data = request.get_json(force=True, silent=True) or {}
    prompt = str(data.get("prompt", "")).strip()
    grade = _clamp_grade(data.get("grade", 8))
    count = int(data.get("count", 5))
    count = max(1, min(20, count))
    timed = bool(data.get("timed", True))
    minutes = int(data.get("minutes", 15))
    minutes = max(1, min(120, minutes))

    ai_questions, ai_topic = try_generate_with_gemini(prompt, count, grade)
    if ai_questions:
        questions = ai_questions
        topic_label = ai_topic
        engine = "gemini"
    else:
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
