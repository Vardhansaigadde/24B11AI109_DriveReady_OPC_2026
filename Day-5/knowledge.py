"""
knowledge.py - RAG (Retrieval-Augmented Generation) over the shop's information.

1. LOAD   shop_info.md
2. SPLIT  it into small chunks (one topic each)
3. EMBED  each chunk into a vector (free local model, no API key)
4. STORE  the vectors in an in-memory vector store
5. SEARCH the closest chunks for a question; the agent answers using only those chunks

If sentence-transformers is not installed, it falls back to simple keyword search,
so the project still runs on a slow laptop.
"""

import os
import re
from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")


class ShopKnowledge:
    def __init__(self, path: str | Path | None = None):
        path = Path(path or Path(__file__).parent / "shop_info.md")
        self.chunks = self._split(path.read_text(encoding="utf-8"))
        self.vector_store = None
        try:
            from langchain_core.vectorstores import InMemoryVectorStore
            from langchain_huggingface import HuggingFaceEmbeddings

            embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)
            self.vector_store = InMemoryVectorStore.from_documents(self.chunks, embeddings)
            self.mode = f"vector search ({EMBEDDING_MODEL})"
        except Exception as e:   # not installed, or the model could not be downloaded
            self.mode = f"keyword search (vector search unavailable: {type(e).__name__})"

    @staticmethod
    def _split(text: str) -> list[Document]:
        """Split by '## ' headings first, then into ~500-character chunks.
        Each chunk keeps its section title so it makes sense on its own."""
        splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
        docs = []
        for section in re.split(r"\n(?=## )", text):
            lines = section.strip().splitlines()
            if not lines or lines[0].startswith("# "):        # skip the document title line
                lines = lines[1:]
            if not lines:
                continue
            title = lines[0].lstrip("# ").strip()
            body = "\n".join(lines[1:]).strip()
            for piece in splitter.split_text(body):
                docs.append(Document(page_content=f"{title}: {piece}", metadata={"section": title}))
        return docs

    def search(self, query: str, k: int = 3) -> list[Document]:
        if self.vector_store is not None:
            return self.vector_store.similarity_search(query, k=k)
        # Fallback: score each chunk by how often the important query words appear in it
        words = {w for w in re.findall(r"[a-z0-9@]+", query.lower()) if len(w) > 2 and w not in STOPWORDS}

        def score(doc: Document) -> int:
            tokens = re.findall(r"[a-z0-9@]+", doc.page_content.lower())
            title = doc.metadata.get("section", "").lower()
            return sum(tokens.count(w) + 2 * (w in title) for w in words)

        return sorted(self.chunks, key=score, reverse=True)[:k]


STOPWORDS = {"the", "and", "you", "your", "what", "who", "how", "are", "can", "for", "any", "is",
             "do", "does", "this", "that", "with", "have", "has", "there", "please", "tell", "about",
             "shop", "store", "our", "from", "when", "which", "will", "want"}
