import os
import json
from flask import Flask, render_template, request, jsonify
import google.generativeai as genai

# MathSprint v10 - Full Grade 1-12 Support
app = Flask(__name__)

api_key = os.environ.get("GEMINI_API_KEY")
if api_key:
    genai.configure(api_key=api_key)

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/generate", methods=["POST"])
def generate_exercises():
    try:
        data = request.get_json() or {}
        grade = max(1, min(12, int(data.get("grade", 3))))
        topics = data.get("topics", "addition")
        count = int(data.get("count", 5))

        prompt = (
            f"Generate exactly {count} math exercises tailored strictly for Grade {grade} (K-12 curriculum) focusing on: {topics}. "
            f"Ensure grade-appropriate difficulty. "
            f"Return ONLY valid JSON as a list of objects with keys 'question', 'answer', and 'explanation'. "
            f"Example format: [{{\"question\": \"2 + 2\", \"answer\": \"4\", \"explanation\": \"Add 2 and 2 to get 4.\"}}]"
        )

        if not api_key:
            exercises = [
                {
                    "question": f"Sample Grade {grade} question {i} for {topics}?",
                    "answer": "42",
                    "explanation": "This is a placeholder explanation since GEMINI_API_KEY is not set."
                }
                for i in range(1, count + 1)
            ]
            return jsonify({"exercises": exercises})

        model = genai.GenerativeModel("gemini-1.5-flash")
        response = model.generate_content(prompt)
        text = response.text.strip()
        
        if text.startswith("```json"):
            text = text[7:]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()

        exercises = json.loads(text)
        return jsonify({"exercises": exercises})

    except Exception as e:
        return jsonify({"error": str(e)}), 400

if __name__ == "__main__":
    app.run(debug=True)
