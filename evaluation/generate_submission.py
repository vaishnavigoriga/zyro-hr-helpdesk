"""
generate_submission.py  -  makes the Kaggle submission file using the SAME RAG pipeline as the website.

Run from the project root (needs GROQ_API_KEY in backend/.env):
    backend\\.venv\\Scripts\\python.exe evaluation\\generate_submission.py

Output: evaluation/submission_new.csv  (the original evaluation/submission.csv is never overwritten)
"""
import csv
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from rag_pipeline import RAGPipeline  # noqa: E402

bot = RAGPipeline().load()
if not bot.llm_configured:
    sys.exit("GROQ_API_KEY is missing. Add it to backend/.env first.")

with open(ROOT / "data" / "original_dataset" / "test.csv", encoding="utf-8") as f:
    questions = list(csv.DictReader(f))

rows = []
for i, q in enumerate(questions, start=1):
    try:
        answer = bot.ask(q["question"]).answer
        status = "OK"
    except Exception as exc:
        answer, status = f"Error: {exc}", "ERROR"
    rows.append({"question_id": q["question_id"], "answer": answer})
    print(f"[{i:02d}/{len(questions)}] {q['question_id']} {status}")
    time.sleep(1)  # be gentle with the free-tier rate limit

out = ROOT / "evaluation" / "submission_new.csv"
with open(out, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=["question_id", "answer"])
    writer.writeheader()
    writer.writerows(rows)
print("Saved", out)
