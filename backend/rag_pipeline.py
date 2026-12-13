"""
rag_pipeline.py
---------------
Step 6-9 of the RAG pipeline:
    QUESTION -> RETRIEVE (FAISS) -> PROMPT + CONTEXT -> GROQ LLM -> ANSWER + SOURCES

The LLM is never "trained" on the HR documents. Every time an employee asks a
question we (1) search FAISS for the most relevant chunks and (2) paste those
chunks into the prompt. The LLM only has to read them and write the answer.
"""
import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from vector_store import get_embeddings, load_or_build

logger = logging.getLogger("rag.pipeline")

BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent
load_dotenv(BACKEND_DIR / ".env")

DATASET_DIR = Path(os.getenv("DATASET_DIR", ROOT_DIR / "data" / "original_dataset"))
VECTOR_DB_DIR = Path(os.getenv("VECTOR_DB_DIR", ROOT_DIR / "vector_db"))
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")  # same model as the notebook
TOP_K = int(os.getenv("TOP_K", "8"))

NOT_FOUND_MSG = (
    "I could not find this information in the available HR policy documents. "
    "Please contact the HR team for clarification."
)
OFF_TOPIC_MSG = (
    "I can only help with questions about Zyro Dynamics HR policies and company "
    "information. Please ask an HR-related question."
)

PROMPT = ChatPromptTemplate.from_template(
    """You are the HR Help Desk assistant for Zyro Dynamics Pvt. Ltd.

Answer the employee's question using ONLY the numbered context passages below.

Rules:
1. Never use outside knowledge and never invent policy details, numbers, dates or names.
2. Be clear, short and friendly. Use short bullet lines starting with "- " when listing items.
   Do not use tables. Mention the policy name once (for example "According to the Leave Policy").
3. If the question depends on the employee's grade (L1-L10), give the rule for the grade(s) the
   passages mention; if the grade is not stated, summarise the rule for every grade.
4. If the question is about HR topics or Zyro Dynamics but the passages do NOT contain the answer
   (or it is about another company), reply with exactly this sentence and nothing else:
   {not_found}
   If the question has several parts and the passages answer only some of them, answer those parts
   and add one line naming the part(s) you could not find, suggesting the employee contact HR.
5. If the question has nothing to do with HR or Zyro Dynamics (sports, coding, general knowledge...),
   reply with exactly this sentence and nothing else:
   {off_topic}
6. After a normal answer, add a final line in this format listing the passage numbers you used:
   SOURCES: 1, 3

Context passages:
{context}

Employee question: {question}

Answer:"""
)


class RAGError(Exception):
    """Base class. `status` is the HTTP status the API should return."""
    status = 500


class MissingApiKeyError(RAGError):
    status = 503


class LLMError(RAGError):
    status = 502


class RetrievalError(RAGError):
    status = 500


@dataclass
class Source:
    source: str
    title: str
    page: int
    snippet: str


@dataclass
class RAGResult:
    answer: str
    found: bool
    sources: list[Source] = field(default_factory=list)


class RAGPipeline:
    def __init__(self):
        self.api_key = os.getenv("GROQ_API_KEY", "").strip()
        self.store = None
        self._chain = None

    # -- startup ---------------------------------------------------------
    def load(self):
        """Load (or build) the FAISS index. Needs the dataset but NOT the API key."""
        self.store = load_or_build(DATASET_DIR, VECTOR_DB_DIR, embeddings=get_embeddings())
        return self

    @property
    def ready(self) -> bool:
        return self.store is not None

    @property
    def llm_configured(self) -> bool:
        return bool(self.api_key) and not self.api_key.startswith("your_")

    def _get_chain(self):
        if not self.llm_configured:
            raise MissingApiKeyError(
                "The Groq API key is not configured. Add GROQ_API_KEY to backend/.env and restart the server."
            )
        if self._chain is None:
            from langchain_groq import ChatGroq  # imported here so the app starts without a key

            llm = ChatGroq(
                model=GROQ_MODEL,
                api_key=self.api_key,
                temperature=0.1,
                max_tokens=2048,
                timeout=45,
                max_retries=2,
            )
            self._chain = PROMPT | llm | StrOutputParser()
        return self._chain

    # -- retrieval -------------------------------------------------------
    @staticmethod
    def _sub_queries(question: str) -> list[str]:
        """Split a multi-part question ("A, B and C?") into short search queries.
        One embedding of a long mixed question tends to match only one topic."""
        parts = [p.strip() for p in re.split(r"[?;,.]|\band\b|\bor\b", question, flags=re.I)]
        parts = [p for p in parts if len(p.split()) >= 2]
        return parts if len(parts) > 1 else []

    def retrieve(self, question: str, k: int = TOP_K, per_part: int = 3, max_chunks: int = 12):
        if not self.ready:
            raise RetrievalError("The knowledge base is not loaded.")
        try:
            docs = list(self.store.similarity_search(question, k=k))
            seen = {d.page_content for d in docs}
            for part in self._sub_queries(question):  # extra chunks for each topic in the question
                for d in self.store.similarity_search(part, k=per_part):
                    if d.page_content not in seen and len(docs) < max_chunks:
                        seen.add(d.page_content)
                        docs.append(d)
            return docs
        except Exception as exc:
            logger.exception("Retrieval failed")
            raise RetrievalError(f"Retrieval failed: {exc}") from exc

    # -- full RAG --------------------------------------------------------
    def ask(self, question: str) -> RAGResult:
        chain = self._get_chain()  # fail fast (and cheaply) if no API key
        docs = self.retrieve(question)
        context = "\n\n".join(
            f"[{i}] ({d.metadata['title']}, page {d.metadata['page']})\n{d.page_content}"
            for i, d in enumerate(docs, start=1)
        )
        logger.info("Retrieved %d chunks: %s", len(docs),
                    [f"{d.metadata['source']}#p{d.metadata['page']}" for d in docs])
        try:
            raw = chain.invoke({
                "context": context,
                "question": question,
                "not_found": NOT_FOUND_MSG,
                "off_topic": OFF_TOPIC_MSG,
            })
        except Exception as exc:
            raise self._translate_llm_error(exc) from exc

        return self._build_result(raw, docs)

    @staticmethod
    def _translate_llm_error(exc: Exception) -> LLMError:
        name = type(exc).__name__
        logger.error("Groq call failed: %s: %s", name, exc)
        if name == "AuthenticationError":
            return LLMError("The Groq API key was rejected. Please check GROQ_API_KEY in backend/.env.")
        if name == "RateLimitError":
            return LLMError("The AI service is receiving too many requests. Please try again in a moment.")
        if name in ("APIConnectionError", "APITimeoutError"):
            return LLMError("Could not reach the AI service. Please check the internet connection and try again.")
        return LLMError("The AI service returned an error. Please try again.")

    @staticmethod
    def _build_result(raw: str, docs) -> RAGResult:
        text = (raw or "").strip()
        if not text:
            return RAGResult(answer=NOT_FOUND_MSG, found=False)
        if text.startswith(NOT_FOUND_MSG[:30]) or text.startswith(OFF_TOPIC_MSG[:30]):
            return RAGResult(answer=text, found=False)

        # Pull out the "SOURCES: 1, 3" line the model was asked to add.
        used: list[int] = []
        match = re.search(r"^\s*\**SOURCES\**\s*:\s*(.+)$", text, re.I | re.M)
        if match:
            used = [int(n) for n in re.findall(r"\d+", match.group(1)) if 1 <= int(n) <= len(docs)]
            text = (text[: match.start()] + text[match.end():]).strip()
        chosen = [docs[n - 1] for n in dict.fromkeys(used)] or docs[:3]  # fallback: top 3

        sources, seen = [], set()
        for d in chosen:
            key = (d.metadata["source"], d.metadata["page"])
            if key in seen:
                continue
            seen.add(key)
            snippet = re.sub(r"\s+", " ", d.page_content.split("\n", 1)[-1]).strip()[:220]
            sources.append(Source(d.metadata["source"], d.metadata["title"], d.metadata["page"], snippet))
        return RAGResult(answer=text, found=True, sources=sources)
