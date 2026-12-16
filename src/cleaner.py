"""HTML cleaning and Markdown normalization utilities."""

from dataclasses import dataclass
import hashlib
import re
from bs4 import BeautifulSoup, Tag
from markdownify import MarkdownConverter

from src.scraper import RawArticle

NOISE_TAGS = ("script", "style", "noscript", "nav", "header", "footer", "aside")
NOISE_PATTERNS = re.compile(
    r"(^|[-_\s])(nav|navbar|footer|sidebar|cookie|banner|ads?|advert|breadcrumb|social-share|feedback)([-_\s]|$)",
    re.IGNORECASE,
)


class _CleanMarkdownConverter(MarkdownConverter):
    """Custom markdownify converter preserving code block languages and relative links."""

    def convert_pre(self, el: Tag, text: str, parent_tags: set) -> str:  # type: ignore[override]
        code_el = el.find("code")
        lang = ""
        if code_el and isinstance(code_el, Tag):
            for cls in code_el.get("class", []) or []:
                if cls.startswith("language-"):
                    lang = cls[len("language-"):]
                    break
                if cls.startswith("lang-"):
                    lang = cls[len("lang-"):]
                    break
            code_text = code_el.get_text()
        else:
            code_text = el.get_text()

        code_text = code_text.strip("\n")
        return f"\n\n```{lang}\n{code_text}\n```\n\n"


@dataclass
class CleanedArticle:
    """Normalized Markdown representation of a support article."""

    article_id: int
    title: str
    slug: str
    html_url: str
    updated_at: str
    markdown: str
    content_hash: str


def slugify(text: str, max_length: int = 80) -> str:
    """Convert an article title into a filesystem-safe slug."""
    slug = text.lower().strip()
    slug = re.sub(r"[^a-z0-9\s-]", "", slug)
    slug = re.sub(r"[\s_-]+", "-", slug).strip("-")
    if len(slug) > max_length:
        slug = slug[:max_length].rstrip("-")
    return slug or "article"


def clean_html_to_markdown(html: str) -> str:
    """Strip navigation/ads/scripts from HTML and convert to clean Markdown."""
    if not html or not html.strip():
        return ""

    soup = BeautifulSoup(html, "html.parser")

    for tag_name in NOISE_TAGS:
        for tag in soup.find_all(tag_name):
            tag.decompose()

    for tag in list(soup.find_all(True)):
        if not isinstance(tag, Tag) or tag.attrs is None:
            continue
        classes = " ".join(tag.get("class", []) or [])
        elem_id = str(tag.get("id") or "")
        role = str(tag.get("role") or "")
        if role in ("navigation", "banner", "complementary"):
            tag.decompose()
            continue
        if NOISE_PATTERNS.search(classes) or NOISE_PATTERNS.search(elem_id):
            tag.decompose()

    converter = _CleanMarkdownConverter(
        heading_style="ATX",
        bullets="-",
        strip=["span"],
    )
    md = converter.convert(str(soup))

    # Normalize excessive blank lines and trailing spaces per line
    lines = [line.rstrip() for line in md.splitlines()]
    normalized = "\n".join(lines)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip()


def compute_content_hash(title: str, body_markdown: str) -> str:
    """Compute SHA-256 hash of normalized title and Markdown body."""
    payload = f"{title.strip()}\n\n{body_markdown.strip()}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def normalize_article(raw: RawArticle) -> CleanedArticle:
    """Convert a RawArticle into a CleanedArticle with frontmatter and hash."""
    body_md = clean_html_to_markdown(raw.body_html)
    content_hash = compute_content_hash(raw.title, body_md)
    slug = f"{slugify(raw.title)}-{raw.article_id}"
    safe_title = raw.title.replace('"', '\\"')

    full_markdown = (
        f"---\n"
        f'title: "{safe_title}"\n'
        f"article_id: {raw.article_id}\n"
        f"article_url: {raw.html_url}\n"
        f"updated_at: {raw.updated_at}\n"
        f"content_hash: {content_hash}\n"
        f"---\n\n"
        f"# {raw.title}\n\n"
        f"Article URL: {raw.html_url}\n\n"
        f"{body_md}\n"
    )

    return CleanedArticle(
        article_id=raw.article_id,
        title=raw.title,
        slug=slug,
        html_url=raw.html_url,
        updated_at=raw.updated_at,
        markdown=full_markdown,
        content_hash=content_hash,
    )
