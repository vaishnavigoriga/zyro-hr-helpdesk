# Zyro Dynamics: AI HR Help Desk

An AI-powered HR chatbot that answers employee questions about leave, salary, benefits, work from home, travel and more, using **only** the company's own policy documents.

I started this as a Kaggle notebook for the NxtWave Academy *Gen AI Project 2* and turned it into a complete full-stack web app: a Python RAG backend, a React chat interface, and a test suite to check that the answers are right.

> **Zyro Dynamics Pvt. Ltd.** is the fictional SaaS company from the project dataset. The HR documents are the course material, and nothing here is real company data.

---

## Table of contents
1. [What it does](#what-it-does)
2. [How it works](#how-it-works)
3. [Tech stack](#tech-stack)
4. [Project structure](#project-structure)
5. [Getting started](#getting-started)
6. [API reference](#api-reference)
7. [Testing](#testing)
8. [What I changed from my original Kaggle notebook](#what-i-changed-from-my-original-kaggle-notebook)
9. [Limitations](#limitations)
10. [Ideas for the future](#ideas-for-the-future)
11. [What I learned](#what-i-learned)

---

## What it does

- **Answers HR questions in plain English.** For example "How much Earned Leave can I carry forward?" or "What is my hotel allowance for international travel?".
- **Stays grounded in the documents.** If the answer isn't in the policies, the bot says so and points the employee to HR. It never makes up a policy.
- **Shows its sources.** Every answer has clickable chips such as `Leave Policy · p.3`. Clicking one opens the actual PDF at that page, so you can verify the answer yourself.
- **Handles grade-based rules.** Many policies depend on the employee's level (L1 to L10), such as notice periods, travel allowances and WFH eligibility. The bot explains these by grade.
- **Handles multi-part questions.** For example "I'm an L5. What are my hotel limit, ESOP eligibility and WFH options?" pulls information from three different policies.
- **Refuses off-topic questions.** Questions about sports, coding or other companies get a polite refusal.
- **Works on any screen.** The interface is responsive, from a 320px phone to a large desktop.

## How it works

The bot uses **RAG (Retrieval-Augmented Generation)**. The language model is never trained on the HR documents. For each question, the app first *finds* the most relevant passages, then *gives them to the model* and asks it to answer from that text only.

```
 Employee question
        │
        ▼
 React chat UI ──fetch──►  FastAPI  (/api/chat)
                              │
                              ▼
              embed the question  (MiniLM, 384 numbers)
                              │
                              ▼
              FAISS finds the closest policy chunks
                              │
                              ▼
        Prompt = rules + numbered chunks + question
                              │
                              ▼
                  Groq LLM writes the answer
                              │
                              ▼
        answer + the sources it used ──► chat UI
```

### The pipeline in detail

| Stage | What happens | Where |
|---|---|---|
| **Extract** | Reads all 11 policy PDFs page by page with `pypdf` (39 pages) | `document_processor.py` |
| **Clean** | Removes the headers and footers repeated on every page (document code, "Confidential", page number) so they don't pollute the search | `document_processor.py` |
| **Chunk** | Splits pages into ~1000-character pieces with 200 characters of overlap, giving **86 chunks**. Each chunk is prefixed with its policy name, such as `[Leave Policy]` | `document_processor.py` |
| **Embed** | Turns every chunk into a 384-number vector using `sentence-transformers/all-MiniLM-L6-v2`. It runs on CPU and is only about 90 MB | `vector_store.py` |
| **Index** | Stores the vectors in a **FAISS** index, saved to `vector_db/` so it's only built once | `vector_store.py` |
| **Retrieve** | Embeds the question and fetches the 8 nearest chunks. If the question has several parts, each part is searched too, with at most 12 chunks in total | `rag_pipeline.py` |
| **Generate** | Sends the chunks and question to the Groq LLM (`openai/gpt-oss-120b`) with strict rules: use only this context, never invent details, say "not found" if unsure | `rag_pipeline.py` |
| **Cite** | The model reports which numbered passages it used, and those become the clickable source chips | `rag_pipeline.py` |

### Guardrails
- The prompt allows answers only from the retrieved text.
- A "not found" reply is returned for HR questions the documents can't answer, such as company revenue or recruitment.
- A separate "off-topic" reply is returned for questions unrelated to HR.
- Empty questions and questions over 500 characters are rejected before they reach the model.
- API problems (missing key, rate limit, no connection) show clear messages instead of crashing.

## Tech stack

| Layer | Tools |
|---|---|
| **Frontend** | React 18, Vite, `react-markdown`, plain CSS |
| **Backend** | Python 3.13, FastAPI, Uvicorn |
| **RAG** | LangChain, `pypdf`, HuggingFace sentence-transformers, FAISS (CPU) |
| **LLM** | Groq API, `openai/gpt-oss-120b` |

I kept it lightweight on purpose. It uses CPU-only embeddings and has no database, and the whole knowledge base is about 86 small vectors, so it runs comfortably on an 8 GB laptop.

## Project structure

```
Zyro-HR-Helpdesk/
├── backend/
│   ├── main.py                  # FastAPI app and endpoints
│   ├── rag_pipeline.py          # retrieval, prompt, Groq call, error handling
│   ├── document_processor.py    # PDF extraction, cleaning, chunking
│   ├── vector_store.py          # embeddings and FAISS index (build / load)
│   ├── requirements.txt
│   └── .env.example             # copy to .env and add your key
├── frontend/
│   ├── src/
│   │   ├── App.jsx              # chat state and calls to the API
│   │   ├── App.css              # responsive styles
│   │   └── components/          # Header, MessageBubble, ChatInput, ...
│   ├── vite.config.js           # dev proxy: /api -> FastAPI
│   └── package.json
├── data/
│   ├── original_dataset/        # the Kaggle dataset, untouched
│   └── original_dataset.zip
├── vector_db/                   # FAISS index (created automatically)
├── notebooks/
│   ├── original_notebook.ipynb  # my first Kaggle attempt, untouched
│   └── corrected_rag_notebook.ipynb
├── evaluation/
│   ├── submission.csv           # my original Kaggle submission, untouched
│   ├── submission_new.csv       # regenerated with the improved pipeline
│   ├── generate_submission.py
│   ├── test_api.py              # end-to-end tests
│   └── test_report.txt          # output of the last test run
└── README.md
```

## Getting started

### What you need
- **Python 3.13** (3.12 should also work)
- **Node.js 18 or newer**
- A free **Groq API key** from <https://console.groq.com/keys>

### 1. Backend

These commands are for Windows PowerShell. On macOS or Linux, use `source .venv/bin/activate` instead of calling `.venv\Scripts\python.exe`.

```powershell
cd backend
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt
copy .env.example .env
```

Open `backend/.env` and put your key in:

```
GROQ_API_KEY=your_key_here
```

Then start the server:

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --port 8000
```

The first start downloads the embedding model (~90 MB) and builds the FAISS index, which takes about a minute. After that it loads in a few seconds.

### 2. Frontend

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open **<http://localhost:5173>** and start asking questions.

### Configuration

All optional, set in `backend/.env`:

| Variable | Default | Purpose |
|---|---|---|
| `GROQ_API_KEY` | none (required) | Your Groq key. It stays on the server and never reaches the browser. |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Which Groq model to use |
| `TOP_K` | `8` | How many chunks to retrieve per question |

> `.env` is in `.gitignore`. Never commit your real key.

## API reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Reports whether the knowledge base is loaded and the API key is configured |
| `POST` | `/api/chat` | Takes `{"question": "..."}` and returns the answer, whether it was found, and the sources |
| `GET` | `/api/documents/{file}.pdf` | Serves a policy PDF so the source chips can open it |

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"question": "How much Earned Leave can I carry forward?"}'
```

```json
{
  "answer": "- You can carry forward up to **45 days** of Earned Leave ...",
  "found": true,
  "sources": [
    { "source": "02_Leave_Policy.pdf", "title": "Leave Policy", "page": 3, "snippet": "..." }
  ]
}
```

Error responses use `{"detail": "..."}` with a suitable status code: `400` for a bad question, `502` for a Groq failure, `503` when the key or knowledge base isn't ready.

The PDF endpoint only serves files that exist in the dataset folder, so path tricks like `../` return 404.

## Testing

I wrote an end-to-end test script that calls the running API. Every expected value was copied from the actual PDFs, and a test passes only if the generated answer contains those facts.

With the backend running:

```powershell
backend\.venv\Scripts\python.exe evaluation\test_api.py
```

| Group | Tests | What it checks |
|---|---|---|
| Answerable questions | 16 | Questions from the competition `test.csv` (leave, payroll, benefits, performance, POSH, notice period, travel and more) must contain the right facts |
| Multi-part question | 1 | An L5 employee asking about travel, ESOP and WFH at once |
| Must refuse | 6 | Job openings, revenue, Salesforce, Zoho, sports and coding questions must be declined with no sources |
| Input validation | 2 | An empty question and an over-long question must return HTTP 400 |

**My last run passed all 25 checks** (full output in `evaluation/test_report.txt`).

A fair caveat: these are keyword checks. They confirm the right facts appear, not that the wording is perfect. I also read many of the answers myself, and I changed the pipeline after the first run exposed a weak spot (see below), so treat this as a solid sanity check rather than a blind benchmark. The tests call a live LLM, so occasional wording differences between runs are normal.

I also checked the website by hand at phone, tablet and desktop sizes, including a 320px-wide screen and a phone in landscape.

## What I changed from my original Kaggle notebook

My first notebook produced a submission, but several answers were wrong or missing. Debugging it taught me the most.

| Problem | What I found | Fix |
|---|---|---|
| **Wrong "not found" answers** (e.g. Earned Leave carry-forward) | The **MMR** retrieval I used deliberately returns *diverse* chunks, which pushed the best chunk out. In my check, the chunk with the answer was in the results for 13 of 16 answerable questions with MMR, against 15 of 16 with plain similarity search | Switched to similarity search and retrieved 8 chunks instead of 4 |
| **Valid questions rejected** | A separate "is this an HR question?" LLM call blocked legitimate ones (e.g. "Am I eligible to work from home at my grade?") and doubled the API calls | One LLM call. The prompt itself handles "not found" and "off-topic" |
| **Noisy search text** | Page headers and footers were embedded as if they were policy content | Cleaned out before chunking |
| **Chunks without context** | A chunk didn't say which policy it came from | Each chunk starts with its policy name |
| **Multi-topic questions failed** | One search for a three-part question matched only one topic and missed the ESOP chunk | Each clause is also searched separately, and the results are merged |
| **Not runnable locally** | Kaggle paths, Kaggle Secrets, an import crash and cells in the wrong order | Local paths, a `.env` file, a pinned working dependency set and a clean notebook |

What I kept because it worked: the embedding model, chunk size and overlap, the Groq model and the low temperature.

I also found that **distance scores alone can't separate in-scope from out-of-scope questions**, since a question about job openings scored about as close as a leave question. So the refusal logic lives in the prompt rather than in a score threshold.

## Limitations

- **No conversation memory.** Each question is answered on its own, so follow-ups like "and for L5?" won't work.
- **English only.** I haven't tested Telugu or Hindi. The embedding model is English-focused, so results there are likely to be poor.
- **PDF tables are flattened.** Text extraction turns tables into plain lines, which occasionally makes grade-by-grade tables harder for the model to read.
- **Free-tier limits.** Groq's free plan has rate limits. The app shows a friendly message if you hit them.
- **Knowledge is limited to the PDFs.** Anything not in the documents gets a "contact HR" reply.
- **No login or chat history.** It's a single-user demo, not a production system.

## Ideas for the future

- Add conversation memory so follow-up questions work
- Let the user say their grade once and apply it to every answer
- Better table extraction for the grade-based tables
- Streaming responses, so the answer appears as it's written
- Multilingual embeddings for Telugu and Hindi support
- Deployment (for example, FastAPI on a cloud host and the React build on static hosting)

## What I learned

- How RAG works end to end, and why **retrieval quality matters more than the model**. Most of my wrong answers were retrieval problems, not LLM problems.
- What embeddings, chunking and a vector index (FAISS) each do, and how to tune them.
- How to build an API with FastAPI and connect it to a React front end.
- How to write prompts that keep a model grounded, and how to test them with real expected answers.
- Small practical things: Windows virtual environments, keeping API keys out of the browser and out of Git, and making a layout work from phones to desktops.

---

*Built as part of the NxtWave Academy Gen AI project, using a fictional company dataset.*
