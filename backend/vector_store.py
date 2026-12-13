"""
vector_store.py
---------------
Step 4-5 of the RAG pipeline:  EMBEDDINGS  ->  FAISS VECTOR DATABASE

* Embeddings turn each chunk of text into a list of 384 numbers. Chunks with
  similar meaning get similar numbers. We use the same small CPU model as the
  Kaggle notebook: sentence-transformers/all-MiniLM-L6-v2 (~90 MB).
* FAISS stores all those vectors and can quickly find the ones closest to the
  vector of a question.

The index is saved in vector_db/ so the (slow) embedding step runs only once.
It is rebuilt automatically if the PDFs or the chunk settings change.
"""
import hashlib
import json
import logging
from pathlib import Path

from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings

from document_processor import CHUNK_OVERLAP, CHUNK_SIZE, build_chunks

logger = logging.getLogger("rag.vectorstore")

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def get_embeddings() -> HuggingFaceEmbeddings:
    return HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )


def _fingerprint(dataset_dir: Path) -> str:
    """A short hash of the PDFs + settings, used to detect when to rebuild."""
    h = hashlib.sha256()
    h.update(f"{EMBEDDING_MODEL}|{CHUNK_SIZE}|{CHUNK_OVERLAP}|v2".encode())
    for pdf in sorted(Path(dataset_dir).rglob("*.pdf")):
        h.update(pdf.name.encode())
        h.update(pdf.read_bytes())
    return h.hexdigest()


def load_or_build(dataset_dir: Path, index_dir: Path, embeddings=None, force_rebuild=False) -> FAISS:
    dataset_dir, index_dir = Path(dataset_dir), Path(index_dir)
    embeddings = embeddings or get_embeddings()
    fp_file = index_dir / "fingerprint.json"
    current_fp = _fingerprint(dataset_dir)

    if not force_rebuild and (index_dir / "index.faiss").exists() and fp_file.exists():
        if json.loads(fp_file.read_text())["fingerprint"] == current_fp:
            logger.info("Loading saved FAISS index from %s", index_dir)
            # The pickle file was created by this app itself, so loading it is safe.
            return FAISS.load_local(str(index_dir), embeddings, allow_dangerous_deserialization=True)
        logger.info("Dataset changed - rebuilding the index")

    chunks = build_chunks(dataset_dir)
    store = FAISS.from_documents(chunks, embeddings)
    index_dir.mkdir(parents=True, exist_ok=True)
    store.save_local(str(index_dir))
    fp_file.write_text(json.dumps({"fingerprint": current_fp, "chunks": len(chunks)}))
    logger.info("Built and saved FAISS index with %d vectors", store.index.ntotal)
    return store
