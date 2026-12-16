"""Sync state persistence and delta detection (added, updated, skipped)."""

from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Dict, List

from src.cleaner import CleanedArticle


@dataclass
class ArticleState:
    """Persisted metadata for a previously synced article."""

    slug: str
    title: str
    html_url: str
    updated_at: str
    content_hash: str
    document_names: List[str] = field(default_factory=list)


@dataclass
class SyncState:
    """Full sync state persisted across daily runs."""

    store_name: str = ""
    last_run_at: str = ""
    articles: Dict[str, ArticleState] = field(default_factory=dict)


@dataclass
class DeltaPlan:
    """Categorized articles for incremental sync."""

    added: List[CleanedArticle] = field(default_factory=list)
    updated: List[CleanedArticle] = field(default_factory=list)
    skipped: List[CleanedArticle] = field(default_factory=list)


def load_state(path: Path) -> SyncState:
    """Load SyncState from JSON file, returning empty state if missing."""
    if not path.exists():
        return SyncState()

    raw = json.loads(path.read_text(encoding="utf-8"))
    articles: Dict[str, ArticleState] = {}
    for key, val in raw.get("articles", {}).items():
        articles[str(key)] = ArticleState(
            slug=val.get("slug", ""),
            title=val.get("title", ""),
            html_url=val.get("html_url", ""),
            updated_at=val.get("updated_at", ""),
            content_hash=val.get("content_hash", ""),
            document_names=list(val.get("document_names", [])),
        )
    return SyncState(
        store_name=raw.get("store_name", ""),
        last_run_at=raw.get("last_run_at", ""),
        articles=articles,
    )


def save_state(path: Path, state: SyncState) -> None:
    """Persist SyncState to JSON file atomically."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "store_name": state.store_name,
        "last_run_at": state.last_run_at,
        "articles": {
            key: {
                "slug": val.slug,
                "title": val.title,
                "html_url": val.html_url,
                "updated_at": val.updated_at,
                "content_hash": val.content_hash,
                "document_names": val.document_names,
            }
            for key, val in sorted(state.articles.items())
        },
    }
    tmp_path = path.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    tmp_path.replace(path)


def detect_delta(articles: List[CleanedArticle], state: SyncState) -> DeltaPlan:
    """Compare freshly scraped articles against saved state to find delta."""
    plan = DeltaPlan()
    for article in articles:
        key = str(article.article_id)
        existing = state.articles.get(key)
        if existing is None:
            plan.added.append(article)
        elif (
            existing.content_hash != article.content_hash
            or existing.updated_at != article.updated_at
        ):
            plan.updated.append(article)
        else:
            plan.skipped.append(article)
    return plan
