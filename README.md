# Zyro Dynamics – AI HR Help Desk

A RAG chatbot website that answers employee HR questions **only** from the real Zyro Dynamics policy documents (the Kaggle dataset).

```
Employee ─► React website ─► FastAPI ─► FAISS search ─► Groq LLM ─► answer + sources ─► React
```

## 1. Quick start (Windows, PowerShell)

You need Python 3.13 (3.12 also fine), Node.js and a free Groq API key (<https://console.groq.com/keys>).

**One-time setup**

```powershell
cd Zyro-HR-Helpdesk\backend
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt
copy .env.example .env        # then open .env and paste your key after GROQ_API_KEY=

cd ..\frontend
npm install
```

**Every time – use two terminals**

```powershell
# Terminal 1 – backend (http://127.0.0.1:8000)
cd Zyro-HR-Helpdesk\backend
.\.venv\Scripts\python.exe -m uvicorn main:app --port 8000

# Terminal 2 – website (http://localhost:5173)
cd Zyro-HR-Helpdesk\frontend
npm run dev
```

Open <http://localhost:5173>. The first start downloads the ~90 MB embedding model and builds the index (about a minute); later starts take a few seconds.

## 2. Folder structure

```
Zyro-HR-Helpdesk/
├── backend/
│   ├── main.py                 FastAPI app: /api/health and /api/chat
│   ├── rag_pipeline.py         retrieval + prompt + Groq call + error handling
│   ├── document_processor.py   PDF extraction, cleaning, chunking
│   ├── vector_store.py         embeddings + FAISS (saved to vector_db/)
│   ├── requirements.txt
│   └── .env.example            copy to .env and add GROQ_API_KEY (never committed)
├── frontend/                   React (Vite) website
│   └── src/ App.jsx, App.css, components/
├── data/
│   ├── original_dataset/       the extracted Kaggle ZIP (untouched): 11 PDFs, test.csv, ...
│   └── original_dataset.zip    the original ZIP, kept as downloaded
├── vector_db/                  FAISS index (auto-built, safe to delete)
├── notebooks/
│   ├── original_notebook.ipynb         your Kaggle notebook, untouched
│   └── corrected_rag_notebook.ipynb    fixed, runs locally
├── evaluation/
│   ├── submission.csv          your original Kaggle submission, untouched
│   ├── generate_submission.py  regenerate a submission with the new pipeline -> submission_new.csv
│   └── test_api.py             end-to-end tests against the running backend
└── README.md
```

## 3. The dataset

`data/original_dataset/` contains 11 policy PDFs (39 pages, ~68k characters): Company Profile, Employee Handbook, Leave, Work From Home, Code of Conduct, Performance Review, Compensation & Benefits, IT & Data Security, POSH, Onboarding & Separation, Travel & Expense. It also has the competition files `test.csv` (20 evaluation questions), `sample submission.csv` and `Starter Notebook.ipynb`.
The PDFs are the **only** knowledge source. `submission.csv` just holds old *answers* to `test.csv`; it is not used as knowledge.

## 4. How it works (plain English)

* **RAG (Retrieval-Augmented Generation)** – the LLM is not trained on your documents. For each question we *find* the relevant paragraphs and *paste them into the prompt*, so the LLM only reads and summarises. That is why it can be told "answer only from this text".
* **Chunking** – a whole PDF is too big to search precisely, so each page is cut into ~1000-character pieces (200 characters overlap so sentences at the edges are not lost).
* **Embeddings** – a small model (`all-MiniLM-L6-v2`, runs on CPU) turns each chunk into 384 numbers. Texts with similar *meaning* get similar numbers, even without shared words.
* **FAISS** – a library that stores those vectors and finds the nearest ones to the question's vector in milliseconds. Without it we would compare against every chunk by hand.
* **Retrieval** – question → embedding → the 8 closest chunks. If the question has several parts ("A, B and C"), each part is also searched separately and the extra chunks are merged in (max 12), because one embedding of a mixed question tends to match only one topic.
* **Groq** – a fast hosted LLM (`openai/gpt-oss-120b`). It gets the 8 chunks + the question and writes the answer, or says it cannot find it.
* **FastAPI** – the Python web server. An *endpoint* is a URL the website can call: `POST /api/chat` takes `{"question": "..."}` and returns `{"answer", "found", "sources"}`. `GET /api/documents/<file>.pdf` serves a policy PDF; the "Sources" chips under each answer link to it (opening at the cited page).
* **React ↔ Python** – the browser runs React; when you press Send, React calls `fetch("/api/chat")`. Vite forwards `/api/*` to FastAPI on port 8000. The API key lives only in `backend/.env`, never in browser code.

## 5. What was fixed from the Kaggle notebook

| Issue | Fix |
|---|---|
| MMR retrieval (k=4) missed the right chunk for Q01, Q02, Q10 → wrong "not found" answers | Similarity search, k=8 (measured: answer present in retrieved chunks for 15/16 answerable questions vs 13/16 with MMR; with k=8 Q10 is covered too) |
| Separate LLM "is it HR?" check rejected valid questions (e.g. Q10 "work from home at my grade") and doubled API calls | One call; the prompt handles not-found and off-topic questions |
| Page headers/footers embedded as text | Removed during cleaning |
| Chunks had no policy name | Each chunk is prefixed with `[Leave Policy]` etc. |
| Kaggle paths/secrets, import crash, cells in the wrong order | Local paths, `.env`, pinned requirements, clean notebook |

Unchanged on purpose: embedding model, chunk size/overlap, Groq model, temperature.

## 6. Testing

With the backend running and the key set:

```powershell
backend\.venv\Scripts\python.exe evaluation\test_api.py
```

It checks the 16 answerable `test.csv` questions against facts taken from the PDFs, a multi-section question, 6 questions that must be refused, and input validation. Results are written to `evaluation/test_report.txt`.

## 7. Limitations

* The bot is stateless: each question is answered on its own (no follow-up memory).
* Answers are only as good as the PDFs; for anything missing it directs the employee to HR.
* The free Groq tier has rate limits; the UI shows a friendly message if you hit them.
