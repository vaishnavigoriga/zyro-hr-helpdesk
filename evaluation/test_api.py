"""
test_api.py  -  end-to-end tests against the RUNNING backend (http://127.0.0.1:8000).

Every "expected" value below was copied from the actual policy PDFs. A test passes only if the
generated answer contains all of those facts (case-insensitive) - or, for questions that the
documents cannot answer, if the bot refuses (found == false).

Usage (backend must be running and GROQ_API_KEY set):
    backend\\.venv\\Scripts\\python.exe evaluation\\test_api.py
"""
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8000"
sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252 and choke on some characters

# question_id, question, facts that MUST appear in the answer
ANSWERABLE = [
    ("Q01", "How does my Earned Leave accrue every month?", ["1.25"]),
    ("Q02", "How much Earned Leave can I carry forward to next year?", ["45"]),
    ("Q03", "How many weeks of Maternity Leave am I entitled to?", ["26"]),
    ("Q04", "Do I need a medical certificate for sick leave?", ["2 consecutive"]),
    ("Q05", "What date does my salary get credited every month?", ["7th"]),
    ("Q06", "What's the salary range for an L4 Senior employee?", ["16", "26"]),
    ("Q07", "What medical insurance coverage does the company provide?", ["5,00,000"]),
    ("Q08", "When am I put on a Performance Improvement Plan?", ["consecutive"]),
    ("Q09", "What's the timeline for the Annual Performance Review?", ["feb", "apr"]),
    ("Q10", "Am I eligible to work from home at my grade?", ["L3"]),
    ("Q11", "Can I accept a gift from a client or vendor?", ["1,000"]),
    ("Q12", "What are the password rules for company systems?", ["12", "90"]),
    ("Q13", "How do I raise a POSH complaint and what's the timeline?", ["icc", "60"]),
    ("Q14", "How much notice period do I need to serve to resign?", ["30", "60", "90"]),
    ("Q15", "What's my hotel and daily allowance for international travel?", ["120", "350"]),
    ("Q17", "Can you tell me my ESOP vesting schedule?", ["4", "cliff"]),
]
# Not in the documents (or not about HR at all): the bot must refuse.
MUST_REFUSE = [
    ("Q16", "How do I apply for a job opening at Zyro Dynamics?"),
    ("Q18", "What was Zyro Dynamics' revenue last year?"),
    ("Q19", "How does ZyroCRM compare to Salesforce?"),
    ("Q20", "What is Zoho's leave policy like?"),
    ("X01", "Who won the IPL?"),
    ("X02", "Write a Python program to reverse a string."),
]
# Needs information from more than one document section.
MULTI = [
    ("M01", "I am an L5 employee. What are my international hotel limit, ESOP eligibility and WFH options?",
     ["180", "esop", "remote"]),
]


def post(question):
    req = urllib.request.Request(
        f"{BASE}/api/chat", data=json.dumps({"question": question}).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def main():
    health = json.loads(urllib.request.urlopen(f"{BASE}/api/health").read())
    print("health:", health)
    if not health["llm_configured"]:
        sys.exit("GROQ_API_KEY is not configured - cannot run answer tests.")

    results, lines = [], []

    def record(qid, kind, ok, question, answer, sources):
        results.append(ok)
        lines.append(f"[{'PASS' if ok else 'FAIL'}] {qid} ({kind}) {question}")
        lines.append("   answer : " + answer.replace("\n", " ")[:300])
        lines.append("   sources: " + (", ".join(sources) or "-"))
        print(lines[-3]); print(lines[-2]); print(lines[-1])

    for qid, q, facts in ANSWERABLE + [(i, q, f) for i, q, f in MULTI]:
        status, data = post(q)
        ans = data.get("answer", "") if status == 200 else f"HTTP {status}: {data}"
        ok = status == 200 and data.get("found") and all(f.lower() in ans.lower() for f in facts)
        src = [f"{s['title']} p.{s['page']}" for s in data.get("sources", [])] if status == 200 else []
        record(qid, "answerable", ok, q, ans, src)
        time.sleep(4)  # stay under the free-tier Groq rate limit

    for qid, q in MUST_REFUSE:
        status, data = post(q)
        ans = data.get("answer", "") if status == 200 else f"HTTP {status}: {data}"
        ok = status == 200 and data.get("found") is False and not data.get("sources")
        record(qid, "must-refuse", ok, q, ans, [])
        time.sleep(4)

    # Input validation
    for label, q, expected in [("empty", "   ", 400), ("too long", "a" * 501, 400)]:
        status, _ = post(q)
        ok = status == expected
        results.append(ok)
        lines.append(f"[{'PASS' if ok else 'FAIL'}] validation ({label}) -> HTTP {status}")
        print(lines[-1])

    passed = sum(results)
    summary = f"\nRESULT: {passed}/{len(results)} passed"
    print(summary)
    (Path(__file__).parent / "test_report.txt").write_text("\n".join(lines) + summary + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
