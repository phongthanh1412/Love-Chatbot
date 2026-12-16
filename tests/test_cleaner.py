"""Unit tests for HTML cleaning and Markdown normalization."""

from src.cleaner import clean_html_to_markdown, normalize_article, slugify
from src.scraper import RawArticle


def test_clean_html_strips_nav_ads_and_scripts() -> None:
    html = """
    <nav><a href="/home">Home</a></nav>
    <div class="ad-banner">Buy now!</div>
    <script>alert('xss');</script>
    <h2>How to Add YouTube</h2>
    <p>Follow <a href="/hc/en-us/articles/999">this guide</a>.</p>
    <pre><code class="language-json">{"type": "youtube"}</code></pre>
    <footer>Copyright 2026</footer>
    """
    md = clean_html_to_markdown(html)

    assert "Home" not in md
    assert "Buy now!" not in md
    assert "alert" not in md
    assert "Copyright" not in md
    assert "## How to Add YouTube" in md
    assert "[this guide](/hc/en-us/articles/999)" in md
    assert "```json" in md
    assert '{"type": "youtube"}' in md


def test_slugify_normalizes_title() -> None:
    assert slugify("How to Add a YouTube Video?") == "how-to-add-a-youtube-video"
    assert slugify("  Split Screens & Zones!!  ") == "split-screens-zones"


def test_normalize_article_includes_frontmatter_and_url() -> None:
    raw = RawArticle(
        article_id=12345,
        title="Add YouTube Video",
        html_url="https://support.optisigns.com/hc/en-us/articles/12345",
        body_html="<p>Step 1: Open Apps.</p>",
        updated_at="2026-01-01T00:00:00Z",
    )
    cleaned = normalize_article(raw)

    assert cleaned.slug == "add-youtube-video-12345"
    assert "Article URL: https://support.optisigns.com/hc/en-us/articles/12345" in cleaned.markdown
    assert len(cleaned.content_hash) == 64
