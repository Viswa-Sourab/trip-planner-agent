"""RAG over destination documents: build, load and query a FAISS index."""

from functools import lru_cache
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langsmith import traceable

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "data" / "documents"
INDEX_DIR = ROOT / "vectorstore"
EMBEDDING_MODEL = "text-embedding-3-small"


def _embeddings() -> OpenAIEmbeddings:
    """Return the embeddings model used for both building and querying."""
    return OpenAIEmbeddings(model=EMBEDDING_MODEL)


def _load_documents() -> list[Document]:
    """Load every .md file, tagging it with city and doc_type from its filename."""
    docs = []
    for path in sorted(DOCS_DIR.glob("*.md")):
        city, _, doc_type = path.stem.partition("_")  # singapore_visa -> singapore, visa
        docs.append(Document(
            page_content=path.read_text(encoding="utf-8"),
            metadata={"source": path.name, "city": city, "doc_type": doc_type},
        ))
    return docs


def build_index() -> FAISS:
    """Chunk and embed all documents, then save a FAISS index to vectorstore/."""
    splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
    chunks = splitter.split_documents(_load_documents())
    db = FAISS.from_documents(chunks, _embeddings())
    db.save_local(str(INDEX_DIR))
    load_index.cache_clear()
    return db


@lru_cache(maxsize=1)
def load_index() -> FAISS:
    """Load the saved FAISS index (cached after the first call)."""
    # Safe here: we only ever load an index this project built itself.
    return FAISS.load_local(str(INDEX_DIR), _embeddings(), allow_dangerous_deserialization=True)


def _docs_for_trace(docs: list[Document]) -> dict:
    """Show retrieved chunks in LangSmith's retriever view (source file + text)."""
    return {"documents": [{"type": "Document", "page_content": d.page_content, "metadata": d.metadata}
                          for d in docs]}


@traceable(run_type="retriever", process_outputs=_docs_for_trace)
def retrieve(
    query: str, city: Optional[str] = None, doc_type: Optional[str] = None, k: int = 4
) -> list[Document]:
    """Return the top-k chunks for a query, optionally filtered by city and/or doc_type."""
    db = load_index()
    metadata_filter = {}
    if city:
        metadata_filter["city"] = city.lower()
    if doc_type:
        metadata_filter["doc_type"] = doc_type.lower()
    if not metadata_filter:
        return db.similarity_search(query, k=k)
    # FAISS filters after searching, so search the whole (small) index to still get k matches.
    return db.similarity_search(query, k=k, filter=metadata_filter, fetch_k=db.index.ntotal)
