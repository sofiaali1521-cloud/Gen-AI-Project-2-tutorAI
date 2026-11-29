"""PDF extraction, chunking, and keyword relevance retrieval for StudyForge AI."""

from __future__ import annotations

import io
import math
import re
from collections import Counter
from typing import Any

from pypdf import PdfReader


class DocumentIndexError(Exception):
    """Raised when a PDF cannot be parsed or contains no extractable text."""


_TOKEN_RE = re.compile(r"[a-zA-Z0-9_]{2,}")
_STOPWORDS = frozenset(
    {
        "the", "and", "for", "that", "this", "with", "from", "are", "was", "were",
        "have", "has", "had", "not", "but", "what", "when", "where", "which", "who",
        "why", "how", "can", "will", "would", "could", "should", "into", "about",
        "your", "their", "there", "been", "being", "also", "more", "than", "then",
    }
)


def tokenize(text: str) -> list[str]:
    """Lowercase alphanumeric tokenizer with stopword filtering."""
    return [tok for tok in _TOKEN_RE.findall(text.lower()) if tok not in _STOPWORDS]


def extract_and_chunk_pdf(
    file_bytes: bytes,
    *,
    chunk_size: int = 900,
    overlap: int = 150,
) -> tuple[int, list[tuple[int, int, str]]]:
    """Extract text page-by-page and split into overlapping chunks.

    Returns (page_count, list of (page_number, chunk_index, chunk_text)).
    """
    if not file_bytes:
        raise DocumentIndexError("Uploaded PDF file is empty.")

    try:
        reader = PdfReader(io.BytesIO(file_bytes))
    except Exception as exc:
        raise DocumentIndexError(f"Could not read PDF file: {exc}") from exc

    page_count = len(reader.pages)
    if page_count == 0:
        raise DocumentIndexError("PDF has zero pages.")

    chunks: list[tuple[int, int, str]] = []
    chunk_idx = 0
    step = max(200, chunk_size - overlap)

    for page_num, page in enumerate(reader.pages, start=1):
        raw_text = (page.extract_text() or "").strip()
        cleaned = re.sub(r"\s+", " ", raw_text)
        if not cleaned:
            continue

        start = 0
        while start < len(cleaned):
            segment = cleaned[start : start + chunk_size].strip()
            if segment:
                chunks.append((page_num, chunk_idx, segment))
                chunk_idx += 1
            if start + chunk_size >= len(cleaned):
                break
            start += step

    if not chunks:
        raise DocumentIndexError(
            "No selectable text was found in this PDF (it may be a scanned image)."
        )

    return page_count, chunks


def retrieve_relevant_chunks(
    query: str,
    chunks: list[dict[str, Any]],
    *,
    top_k: int = 4,
) -> list[dict[str, Any]]:
    """Rank chunks against a query using lightweight BM25-style scoring."""
    if not chunks:
        return []

    query_tokens = tokenize(query)
    if not query_tokens:
        return chunks[:top_k]

    doc_freqs: Counter[str] = Counter()
    tokenized_docs: list[Counter[str]] = []
    lengths: list[int] = []

    for ch in chunks:
        toks = tokenize(ch["text"])
        counts = Counter(toks)
        tokenized_docs.append(counts)
        lengths.append(len(toks) or 1)
        for t in counts:
            doc_freqs[t] += 1

    num_docs = len(chunks)
    avg_len = sum(lengths) / num_docs
    k1 = 1.4
    b = 0.75

    scored: list[tuple[float, dict[str, Any]]] = []
    for idx, ch in enumerate(chunks):
        score = 0.0
        counts = tokenized_docs[idx]
        doc_len = lengths[idx]
        for term in query_tokens:
            tf = counts.get(term, 0)
            if tf == 0:
                continue
            df = doc_freqs.get(term, 0)
            idf = math.log((num_docs - df + 0.5) / (df + 0.5) + 1.0)
            denom = tf + k1 * (1.0 - b + b * (doc_len / avg_len))
            score += idf * ((tf * (k1 + 1.0)) / denom)
        if score > 0:
            scored.append((score, ch))

    scored.sort(key=lambda item: item[0], reverse=True)
    if not scored:
        return chunks[:top_k]
    return [item[1] for item in scored[:top_k]]


def format_grounding_context(chunks: list[dict[str, Any]]) -> str:
    """Format retrieved chunks with explicit page citations for prompt grounding."""
    if not chunks:
        return ""
    lines = ["### Uploaded Study Material Excerpts"]
    for ch in chunks:
        lines.append(f"- **[Page {ch['page_number']}]** {ch['text']}")
    return "\n".join(lines)
