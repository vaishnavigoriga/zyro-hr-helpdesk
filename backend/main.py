"""
main.py  -  the FastAPI web server.

It exposes two API endpoints that the React website calls with fetch():
    GET  /api/health   -> is the server ready? (knowledge base loaded? API key set?)
    POST /api/chat     -> {"question": "..."}  ->  {"answer": "...", "sources": [...]}

Run it with:   uvicorn main:app --reload --port 8000
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from rag_pipeline import DATASET_DIR, GROQ_MODEL, RAGError, RAGPipeline

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("rag.api")

MAX_QUESTION_CHARS = 500
pipeline = RAGPipeline()
startup_error: str | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Runs once when the server starts: load the FAISS index into memory."""
    global startup_error
    try:
        pipeline.load()
        if not pipeline.llm_configured:
            logger.warning("GROQ_API_KEY is not set - /api/chat will return an error until it is added to backend/.env")
    except FileNotFoundError as exc:
        startup_error = str(exc)
        logger.error("Knowledge base could not be loaded: %s", exc)
    except Exception as exc:  # keep the server alive so /api/health can explain the problem
        startup_error = f"Knowledge base failed to load: {exc}"
        logger.exception("Startup failure")
    yield


app = FastAPI(title="Zyro Dynamics HR Help Desk API", lifespan=lifespan)

# CORS lets the React dev server (a different port) call this API from the browser.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class ChatRequest(BaseModel):
    question: str


class SourceOut(BaseModel):
    source: str
    title: str
    page: int
    snippet: str


class ChatResponse(BaseModel):
    answer: str
    found: bool
    sources: list[SourceOut]


@app.exception_handler(RAGError)
async def rag_error_handler(request: Request, exc: RAGError):
    logger.error("RAG error: %s", exc)
    return JSONResponse(status_code=exc.status, content={"detail": str(exc)})


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception):
    logger.exception("Unexpected error")
    return JSONResponse(status_code=500, content={"detail": "Something went wrong on the server. Please try again."})


@app.get("/api/health")
def health():
    return {
        "status": "ok" if pipeline.ready and pipeline.llm_configured else "degraded",
        "knowledge_base_loaded": pipeline.ready,
        "chunks": pipeline.store.index.ntotal if pipeline.ready else 0,
        "llm_configured": pipeline.llm_configured,
        "model": GROQ_MODEL,
        "problem": startup_error or (None if pipeline.llm_configured else "GROQ_API_KEY is not set in backend/.env"),
    }


@app.get("/api/documents/{filename}")
def get_document(filename: str):
    """Serve a policy PDF so the 'Sources' chips can open it. Only PDFs that exist in the
    dataset folder can be requested (looked up by exact name, so no path tricks like '../')."""
    available = {p.name: p for p in DATASET_DIR.rglob("*.pdf")}
    path = available.get(filename)
    if path is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return FileResponse(path, media_type="application/pdf", filename=path.name, content_disposition_type="inline")


@app.post("/api/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    question = " ".join(req.question.split())  # trim + collapse whitespace
    if not question:
        raise HTTPException(status_code=400, detail="Please type a question.")
    if len(question) > MAX_QUESTION_CHARS:
        raise HTTPException(status_code=400, detail=f"Question is too long (max {MAX_QUESTION_CHARS} characters).")
    if not pipeline.ready:
        raise HTTPException(
            status_code=503,
            detail=startup_error or "The HR knowledge base is not loaded yet. Please try again shortly.",
        )
    logger.info("Question: %s", question)
    result = pipeline.ask(question)
    return ChatResponse(
        answer=result.answer,
        found=result.found,
        sources=[SourceOut(**s.__dict__) for s in result.sources],
    )
