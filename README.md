# MathSprint 🚀

Arcade-style math platform for teachers and students.

## Features
- **Teacher**: Generate questions with Gemini AI → Assign to class via code → Printable worksheets
- **Student**: Join with class code → Complete assignments → Play games
- **Games**:
  - AdSumudi (with your rules: target caps, Fun Ones = +/− only, interactive combine)
  - Number Blitz
  - Fraction Frenzy
  - Equation Builder
  - Math Tower
  - Speed Round

## Setup

1. Create a virtual environment (recommended):
```bash
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Add your Gemini API key:
```bash
cp .env.example .env
# then edit .env and put your real key
```

4. Run the app:
```bash
streamlit run app.py
```

## Notes
- The `.env` file is git-ignored so your key stays private.
- Without a Gemini key the app still works using demo questions.
- This is a fully working interactive prototype. Real multi-user persistence would need a database (Supabase, Firebase, etc.).

## AdSumudi Rules Implemented
- Card Difficulty ★ → target ≤ ~15
- ★★ → ≤ ~25
- ★★★ → ≤ ~40
- Fun Ones → only + and −, target always ≤ 15
- Click number → operation → second number → result appears in the second number’s slot
"# MathSprint" 
