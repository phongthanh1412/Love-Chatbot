"""Heading-aware Markdown chunker for knowledge base indexing."""

from dataclasses import dataclass
import re
from typing import List

from src.cleaner import CleanedArticle


@dataclass
class ArticleChunk:
    """A single chunk of an article ready for embedding/indexing."""

    article_id: int
    slug: str
    chunk_index: int
    total_chunks: int
    text: str


_FRONTMATTER_RE = re.compile(r"^---\n.*?\n---\n+", re.DOTALL)
_HEADING_RE = re.compile(r"(?=^#{1,3}\s+)", re.MULTILINE)


def _strip_frontmatter(markdown: str) -> str:
    return _FRONTMATTER_RE.sub("", markdown, count=1).strip()


def _split_preserving_code_blocks(text: str) -> List[str]:
    """Split text into paragraphs while keeping fenced code blocks intact."""
    parts: List[str] = []
    current: List[str] = []
    in_code = False

    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code = not in_code
            current.append(line)
            continue

        if not in_code and stripped == "":
            if current:
                parts.append("\n".join(current).strip())
                current = []
        else:
            current.append(line)

    if current:
        parts.append("\n".join(current).strip())

    return [p for p in parts if p]


def chunk_markdown(
    body: str,
    chunk_size: int = 1500,
    chunk_overlap: int = 150,
) -> List[str]:
    """Split Markdown into heading-aware chunks with bounded size and overlap."""
    clean_body = _strip_frontmatter(body)
    if not clean_body:
        return []

    sections = [s.strip() for s in _HEADING_RE.split(clean_body) if s.strip()]
    raw_chunks: List[str] = []

    for section in sections:
        if len(section) <= chunk_size:
            raw_chunks.append(section)
            continue

        paragraphs = _split_preserving_code_blocks(section)
        current_buf = ""

        for para in paragraphs:
            if not current_buf:
                current_buf = para
            elif len(current_buf) + 2 + len(para) <= chunk_size:
                current_buf = f"{current_buf}\n\n{para}"
            else:
                raw_chunks.append(current_buf)
                overlap_tail = current_buf[-chunk_overlap:].lstrip() if chunk_overlap > 0 else ""
                if overlap_tail and len(overlap_tail) + 2 + len(para) <= chunk_size:
                    current_buf = f"{overlap_tail}\n\n{para}"
                else:
                    current_buf = para

            # Handle single oversized paragraph/code block
            while len(current_buf) > chunk_size and "\n" not in current_buf[:chunk_size]:
                raw_chunks.append(current_buf[:chunk_size])
                step = max(1, chunk_size - chunk_overlap)
                current_buf = current_buf[step:]

        if current_buf:
            raw_chunks.append(current_buf)

    return raw_chunks


def chunk_article(
    article: CleanedArticle,
    chunk_size: int = 1500,
    chunk_overlap: int = 150,
) -> List[ArticleChunk]:
    """Produce ArticleChunk objects with Title and Article URL context headers."""
    text_chunks = chunk_markdown(
        article.markdown,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    if not text_chunks:
        text_chunks = [article.title]

    total = len(text_chunks)
    result: List[ArticleChunk] = []
    for idx, chunk_text in enumerate(text_chunks, start=1):
        contextualized = (
            f"Title: {article.title}\n"
            f"Article URL: {article.html_url}\n"
            f"Chunk: {idx}/{total}\n\n"
            f"{chunk_text}"
        )
        result.append(
            ArticleChunk(
                article_id=article.article_id,
                slug=article.slug,
                chunk_index=idx,
                total_chunks=total,
                text=contextualized,
            )
        )
    return result
