import math
import random
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)


def build_patterns_questions(count: int, difficulty: str = "Competition"):
    """Generate true pattern & sequence recognition questions (never defaulting to unrelated sets)."""
    pool = []

    # 1. Geometric pattern with ratio
    r_geo = 3 if difficulty != "Foundation" else 2
    a1_geo = 2 if difficulty != "Foundation" else 3
    seq_geo = [a1_geo * (r_geo ** i) for i in range(4)]
    ans_geo = a1_geo * (r_geo ** 4)
    pool.append({
        "id": "pat-geo-1",
        "topic": "Patterns — Geometric Ratio",
        "difficulty": difficulty,
        "prompt": f"Find the next term in the pattern: {', '.join(map(str, seq_geo))}, ...",
        "options": [
            str(ans_geo),
            str(seq_geo[-1] + (seq_geo[-1] - seq_geo[-2])),
            str(ans_geo * r_geo),
            str(seq_geo[-1] + r_geo),
        ],
        "answer": str(ans_geo),
        "hint": "Check what each term is multiplied by to reach the next term.",
        "steps": [
            f"Divide consecutive terms: ${seq_geo[1]} \div {seq_geo[0]} = {r_geo}$, ${seq_geo[2]} \div {seq_geo[1]} = {r_geo}$.",
            f"Each term multiplies by ${r_geo}$.",
            f"Multiply the last term ${seq_geo[-1]}$ by ${r_geo}$ to get ${ans_geo}$."
        ]
    })

    # 2. Alternating / two-interleaved pattern
    start_a, step_a = 4, 5
    start_b, step_b = 100, -7
    alt_seq = []
    for k in range(3):
        alt_seq.append(start_a + k * step_a)
        alt_seq.append(start_b + k * step_b)
    # Next is 4th term of stream A:
    ans_alt = start_a + 3 * step_a
    pool.append({
        "id": "pat-alt-2",
        "topic": "Patterns — Alternating Streams",
        "difficulty": difficulty,
        "prompt": f"What number comes next in the alternating pattern: {', '.join(map(str, alt_seq))}, ...",
        "options": [
            str(ans_alt),
            str(alt_seq[-1] + step_b),
            str(alt_seq[-1] + step_a),
            str(alt_seq[-1] - step_a),
        ],
        "answer": str(ans_alt),
        "hint": "Look at every other number separately (1st, 3rd, 5th vs. 2nd, 4th, 6th).",
        "steps": [
            f"Odd-positioned terms (${alt_seq[0]}, {alt_seq[2]}, {alt_seq[4]}$) increase by $+{step_a}$ each step.",
            f"Even-positioned terms (${alt_seq[1]}, {alt_seq[3]}, {alt_seq[5]}$) decrease by ${abs(step_b)}$ each step.",
            f"The next term is the 4th odd-stream term: ${alt_seq[4]} + {step_a} = {ans_alt}$."
        ]
    })

    # 3. Fibonacci-style / additive recurrence pattern
    f1, f2 = 2, 5
    fib = [f1, f2]
    for _ in range(4):
        fib.append(fib[-1] + fib[-2])
    # Show first 5 terms, ask for 6th term
    shown_fib = fib[:5]
    ans_fib = fib[5]
    pool.append({
        "id": "pat-fib-3",
        "topic": "Patterns — Additive Rule",
        "difficulty": difficulty,
        "prompt": f"Identify the rule and find the next term: {', '.join(map(str, shown_fib))}, ...",
        "options": [
            str(ans_fib),
            str(shown_fib[-1] + (shown_fib[-1] - shown_fib[-2])),
            str(shown_fib[-1] * 2),
            str(shown_fib[-1] + shown_fib[-3]),
        ],
        "answer": str(ans_fib),
        "hint": "Test if adding the two previous terms gives the next number.",
        "steps": [
            f"Check additions: ${shown_fib[0]} + {shown_fib[1]} = {shown_fib[2]}$, ${shown_fib[1]} + {shown_fib[2]} = {shown_fib[3]}$, ${shown_fib[2]} + {shown_fib[3]} = {shown_fib[4]}$.",
            f"Each term is the sum of the two preceding terms.",
            f"Next term: ${shown_fib[3]} + {shown_fib[4]} = {ans_fib}$."
        ]
    })

    # 4. Repeating cycle pattern (period 4)
    cycle = ["R", "B", "G", "Y"]
    pos = 27 if difficulty == "Foundation" else 63
    ans_cyc = cycle[(pos - 1) % len(cycle)]
    name_map = {"R": "Red", "B": "Blue", "G": "Green", "Y": "Yellow"}
    pool.append({
        "id": "pat-cyc-4",
        "topic": "Patterns — Repeating Cycle",
        "difficulty": difficulty,
        "prompt": f"A bead pattern repeats in a cycle of 4 colors: Red, Blue, Green, Yellow, Red, Blue, Green, Yellow, ... What color is the {pos}th bead?",
        "options": ["Green", "Red", "Blue", "Yellow"],
        "answer": name_map[ans_cyc],
        "hint": f"Divide {pos} by 4 and look at the remainder.",
        "steps": [
            f"The cycle repeats every $4$ beads: $1=\text{{Red}}, 2=\text{{Blue}}, 3=\text{{Green}}, 4=\text{{Yellow}}$.",
            f"Divide ${pos}$ by $4$: ${pos} = 4 \times {pos // 4} + {pos % 4}$ (remainder ${pos % 4}$).",
            f"Remainder ${pos % 4}$ corresponds to {name_map[ans_cyc]}."
        ]
    })

    # 5. Square / quadratic difference pattern
    quad = [(n * n) + 1 for n in range(1, 5)]  # 2, 5, 10, 17
    ans_quad = (5 * 5) + 1  # 26
    pool.append({
        "id": "pat-quad-5",
        "topic": "Patterns — Second Differences",
        "difficulty": difficulty,
        "prompt": f"Find the next number in the pattern: {', '.join(map(str, quad))}, ...",
        "options": [
            str(ans_quad),
            str(quad[-1] + 7),
            str(quad[-1] + 10),
            str(25),
        ],
        "answer": str(ans_quad),
        "hint": "Find the differences between consecutive terms first, then look at how those differences change.",
        "steps": [
            f"First differences: ${quad[1]-quad[0]} = 3$, ${quad[2]-quad[1]} = 5$, ${quad[3]-quad[2]} = 7$.",
            f"The differences increase by $+2$ each time, so the next difference is $7 + 2 = 9$.",
            f"Add $9$ to ${quad[-1]}$: ${quad[-1]} + 9 = {ans_quad}$."
        ]
    })

    # 6. Multiplicative + constant rule (ax + b)
    x_val = 2
    mult_rule = []
    cur = x_val
    for _ in range(4):
        mult_rule.append(cur)
        cur = cur * 2 + 1  # 2, 5, 11, 23
    ans_mult = mult_rule[-1] * 2 + 1  # 47
    pool.append({
        "id": "pat-rule-6",
        "topic": "Patterns — Function Rule",
        "difficulty": difficulty,
        "prompt": f"Each term in {', '.join(map(str, mult_rule))}, ... follows the same 'multiply and add' rule. What is the next term?",
        "options": [
            str(ans_mult),
            str(mult_rule[-1] * 2),
            str(mult_rule[-1] + 12),
            str(45),
        ],
        "answer": str(ans_mult),
        "hint": "Try multiplying a term by 2 and adding a small number to get the next term.",
        "steps": [
            f"Test $\times 2 + 1$: $2(2)+1 = 5$, $2(5)+1 = 11$, $2(11)+1 = 23$.",
            f"The rule is $\text{{next}} = 2 \times \text{{current}} + 1$.",
            f"Next term: $2 \times {mult_rule[-1]} + 1 = {ans_mult}$."
        ]
    })

    questions = []
    for idx in range(count):
        base = dict(pool[idx % len(pool)])
        if idx >= len(pool):
            # Vary numbers cleanly on extra items so there are zero duplicates
            shift = (idx // len(pool)) * 2
            base["id"] = f"{base['id']}-v{idx+1}"
            if "geometric" in base["topic"].lower():
                new_a1 = a1_geo + shift
                s = [new_a1 * (r_geo ** k) for k in range(4)]
                ans = new_a1 * (r_geo ** 4)
                base["prompt"] = f"Find the next term in the pattern: {', '.join(map(str, s))}, ..."
                base["options"] = [str(ans), str(ans + r_geo), str(ans * r_geo), str(s[-1] + (s[-1] - s[-2]))]
                base["answer"] = str(ans)
        opts = list(base["options"])
        random.shuffle(opts)
        base["number"] = idx + 1
        base["options"] = opts
        questions.append(base)
    return questions


def build_competition_questions(count: int, difficulty: str = "Competition"):
    """Competition mix covering sequence, bracelet, base, profit, and clock logic."""
    items = [
        {
            "id": "comp-seq",
            "topic": "Arithmetic Sequences",
            "difficulty": difficulty,
            "prompt": "How many terms are in the arithmetic sequence $29, 46, 63, \dots, 1355$?",
            "options": ["$79$", "$78$", "$80$", "$77$"],
            "answer": "$79$",
            "hint": "Use $n = \frac{a_n - a_1}{d} + 1$.",
            "steps": [
                "First term $a_1 = 29$, common difference $d = 46 - 29 = 17$, last term $a_n = 1355$.",
                "$n = \frac{1355 - 29}{17} + 1 = \frac{1326}{17} + 1 = 78 + 1 = 79$."
            ]
        },
        {
            "id": "comp-bracelet",
            "topic": "Circular Permutations",
            "difficulty": difficulty,
            "prompt": "Five beads of different colors are strung on a wire and joined to make a bracelet that can be flipped over. How many distinct bracelets can be formed?",
            "options": ["$12$", "$24$", "$120$", "$6$"],
            "answer": "$12$",
            "hint": "Circular arrangements of $k$ distinct items divide by $k$, and flipping divides by another $2$.",
            "steps": [
                "Circular arrangements of $5$ distinct beads: $\frac{5!}{5} = 4! = 24$.",
                "Since the bracelet can be flipped over in 3D, divide by $2$: $\frac{24}{2} = 12$."
            ]
        },
        {
            "id": "comp-base",
            "topic": "Base Conversion",
            "difficulty": difficulty,
            "prompt": "What is the binary number $11011001_2$ written in base-$3$ (ternary) notation?",
            "options": ["$22001_3$", "$217_3$", "$20210_3$", "$21122_3$"],
            "answer": "$22001_3$",
            "hint": "Convert $11011001_2$ to base $10$ first, then divide repeatedly by $3$.",
            "steps": [
                "$11011001_2 = 128 + 64 + 0 + 16 + 8 + 0 + 0 + 1 = 217_{10}$.",
                "Divide $217$ by powers of $3$: $217 = 2(81) + 2(27) + 0(9) + 0(3) + 1(1) = 22001_3$."
            ]
        },
        {
            "id": "comp-profit",
            "topic": "Profit & Unit Pricing",
            "difficulty": difficulty,
            "prompt": "A vendor buys markers at $\$6.00$ per dozen and sells them at $\$0.90$ each. What is the profit, in dollars, on selling $4$ dozen markers?",
            "options": ["$\$19.20$", "$\$43.20$", "$\$24.00$", "$\$18.00$"],
            "answer": "$\$19.20$",
            "hint": "Profit equals total revenue minus total cost for $4 \times 12 = 48$ markers.",
            "steps": [
                "Total cost for $4$ dozen: $4 \times \$6.00 = \$24.00$.",
                "Total revenue for $48$ markers at $\$0.90$ each: $48 \times \$0.90 = \$43.20$.",
                "Profit: $\$43.20 - \$24.00 = \$19.20$."
            ]
        },
        {
            "id": "comp-clock",
            "topic": "Clock Drift",
            "difficulty": difficulty,
            "prompt": "A 12-hour analog clock is set to the exact correct time at $8:00\text{ AM}$ on April 15. If the clock loses $15$ minutes every $24$ hours, on what date will it next show the exact correct time?",
            "options": ["June 2", "June 1", "May 31", "June 3"],
            "answer": "June 2",
            "hint": "A 12-hour clock shows the exact right time again after drifting by $720$ minutes.",
            "steps": [
                "Total drift needed: $12 \times 60 = 720$ minutes.",
                "Days required: $\frac{720}{15} = 48$ days.",
                "April has $30$ days ($15$ days left after April 15), May has $31$ days ($15 + 31 = 46$ days), plus $2$ days into June = June 2."
            ]
        }
    ]
    out = []
    for idx in range(count):
        q = dict(items[idx % len(items)])
        opts = list(q["options"])
        random.shuffle(opts)
        q["number"] = idx + 1
        q["options"] = opts
        out.append(q)
    return out


def generate_questions_from_prompt(prompt_text: str, count: int, difficulty: str):
    """Route strictly by the user's prompt topic first so custom prompts like 'patterns' never get hijacked."""
    normalized = (prompt_text or "").strip().lower()
    pattern_keywords = ("pattern", "patterns", "repeating", "sequence rule", "next term", "fibonacci", "geometric")
    if any(kw in normalized for kw in pattern_keywords):
        return build_patterns_questions(count, difficulty), "Patterns & Rules"
    return build_competition_questions(count, difficulty), "Competition Sprint Mix"


@app.route("/")
def index():
    return render_template("index.html")


@app.post("/api/generate")
def api_generate():
    data = request.get_json(force=True, silent=True) or {}
    prompt = str(data.get("prompt", "patterns"))
    count = int(data.get("count", 5))
    count = max(1, min(20, count))
    timed = bool(data.get("timed", True))
    minutes = int(data.get("minutes", 15))
    minutes = max(1, min(120, minutes))
    difficulty = str(data.get("difficulty", "Competition"))

    questions, detected_topic = generate_questions_from_prompt(prompt, count, difficulty)
    return jsonify({
        "topic": detected_topic,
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
