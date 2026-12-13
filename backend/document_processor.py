"""
document_processor.py
---------------------
Step 1-3 of the RAG pipeline:  EXTRACT  ->  CLEAN  ->  CHUNK

* Extract: read every PDF in the Kaggle dataset page by page (pypdf).
* Clean:   remove the header/footer lines that are repeated on every page
           ("Doc Code: ...", "Confidential - For Internal Use Only", "Page 2").
           They carry no policy information and only add noise to the embeddings.
* Chunk:   split the text into ~1000-character pieces with 200 characters of
           overlap (same settings as the original Kaggle notebook).
"""
import logging
import re
from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

logger = logging.getLogger("rag.documents")

# Same values as the original notebook - they worked well, so we keep them.
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200

# Lines that repeat on every page and should be removed.
_NOISE_PATTERNS = [
    re.compile(r"Doc Code:", re.I),                 # running header
    re.compile(r"^\s*Confidential\b.*Internal Use Only", re.I),  # running footer
    re.compile(r"^\s*Page\s+\d+\s*$", re.I),        # bare page number
]


def clean_text(text: str) -> str:
    """Drop repeated header/footer lines and tidy whitespace."""
    kept = []
    for line in text.splitlines():
        if any(p.search(line) for p in _NOISE_PATTERNS):
            continue
        kept.append(line.strip())
    cleaned = "\n".join(kept)
    return re.sub(r"\n{3,}", "\n\n", cleaned).strip()


def _title_from_filename(name: str) -> str:
    """'02_Leave_Policy.pdf' -> 'Leave Policy'"""
    stem = Path(name).stem
    stem = re.sub(r"^\d+_", "", stem)
    return stem.replace("_", " ")


def load_pdf_documents(dataset_dir: Path) -> list[Document]:
    """Read every PDF under dataset_dir. One Document per page."""
    dataset_dir = Path(dataset_dir)
    pdf_files = sorted(dataset_dir.rglob("*.pdf"))
    if not pdf_files:
        raise FileNotFoundError(
            f"No PDF files found under '{dataset_dir}'. "
            "Make sure the Kaggle dataset is extracted into data/original_dataset/."
        )

    documents: list[Document] = []
    for pdf_path in pdf_files:
        try:
            reader = PdfReader(pdf_path)
        except Exception as exc:  # corrupt / unreadable PDF
            logger.error("Could not read %s: %s", pdf_path.name, exc)
            continue
        for page_number, page in enumerate(reader.pages, start=1):
            text = clean_text(page.extract_text() or "")
            if text:
                documents.append(
                    Document(
                        page_content=text,
                        metadata={
                            "source": pdf_path.name,
                            "title": _title_from_filename(pdf_path.name),
                            "page": page_number,
                        },
                    )
                )
    logger.info("Loaded %d pages from %d PDFs", len(documents), len(pdf_files))
    if not documents:
        raise ValueError("PDFs were found but no text could be extracted from them.")
    return documents


def split_documents(documents: list[Document]) -> list[Document]:
    """Cut pages into overlapping chunks and label each chunk with its policy title."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_documents(documents)
    # Put the policy name at the top of every chunk so that the embedding
    # "knows" which policy the text belongs to (e.g. "Leave Policy").
    for chunk in chunks:
        chunk.page_content = f"[{chunk.metadata['title']}]\n{chunk.page_content}"
    logger.info("Created %d chunks", len(chunks))
    return chunks


def build_chunks(dataset_dir: Path) -> list[Document]:
    return split_documents(load_pdf_documents(dataset_dir))
