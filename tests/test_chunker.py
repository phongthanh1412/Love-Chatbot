"""Unit tests for heading-aware Markdown chunking."""

from src.chunker import chunk_article, chunk_markdown
from src.cleaner import CleanedArticle


def test_chunk_markdown_preserves_headings_and_code_blocks() -> None:
    body = """# Section One

Intro paragraph.

```python
def hello():
    print("line 1")

    print("line 2")
```

## Section Two

Second section content.
"""
    chunks = chunk_markdown(body, chunk_size=500, chunk_overlap=50)
    assert len(chunks) == 2
    assert "# Section One" in chunks[0]
    assert 'print("line 2")' in chunks[0]
    assert "## Section Two" in chunks[1]


def test_chunk_article_adds_metadata_header() -> None:
    article = CleanedArticle(
        article_id=42,
        title="Weather App Setup",
        slug="weather-app-setup-42",
        html_url="https://support.optisigns.com/hc/en-us/articles/42",
        updated_at="2026-01-01T00:00:00Z",
        markdown="# Weather App Setup\n\nConfigure your location.",
        content_hash="abc123",
    )
    chunks = chunk_article(article, chunk_size=500, chunk_overlap=50)
    assert len(chunks) == 1
    assert "Title: Weather App Setup" in chunks[0].text
    assert "Article URL: https://support.optisigns.com/hc/en-us/articles/42" in chunks[0].text
    assert chunks[0].chunk_index == 1
    assert chunks[0].total_chunks == 1
