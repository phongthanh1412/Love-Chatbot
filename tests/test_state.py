"""Unit tests for sync state persistence and delta detection."""

from pathlib import Path

from src.cleaner import CleanedArticle
from src.state import ArticleState, SyncState, detect_delta, load_state, save_state


def _make_article(article_id: int, content_hash: str, updated_at: str = "2026-01-01T00:00:00Z") -> CleanedArticle:
    return CleanedArticle(
        article_id=article_id,
        title=f"Article {article_id}",
        slug=f"article-{article_id}",
        html_url=f"https://support.optisigns.com/hc/en-us/articles/{article_id}",
        updated_at=updated_at,
        markdown=f"# Article {article_id}",
        content_hash=content_hash,
    )


def test_detect_delta_added_updated_skipped() -> None:
    state = SyncState(
        store_name="fileSearchStores/test",
        articles={
            "1": ArticleState(
                slug="article-1",
                title="Article 1",
                html_url="https://example.com/1",
                updated_at="2026-01-01T00:00:00Z",
                content_hash="hash-1",
                document_names=["doc-1"],
            ),
            "2": ArticleState(
                slug="article-2",
                title="Article 2",
                html_url="https://example.com/2",
                updated_at="2026-01-01T00:00:00Z",
                content_hash="hash-2-old",
                document_names=["doc-2"],
            ),
        },
    )

    articles = [
        _make_article(1, "hash-1"),      # unchanged -> skipped
        _make_article(2, "hash-2-new"),  # changed hash -> updated
        _make_article(3, "hash-3"),      # new -> added
    ]

    plan = detect_delta(articles, state)
    assert [a.article_id for a in plan.skipped] == [1]
    assert [a.article_id for a in plan.updated] == [2]
    assert [a.article_id for a in plan.added] == [3]


def test_state_round_trip(tmp_path: Path) -> None:
    state_file = tmp_path / "sync_state.json"
    original = SyncState(
        store_name="fileSearchStores/xyz",
        last_run_at="2026-01-02T00:00:00Z",
        articles={
            "10": ArticleState(
                slug="sample-10",
                title="Sample",
                html_url="https://example.com/10",
                updated_at="2026-01-01T00:00:00Z",
                content_hash="deadbeef",
                document_names=["fileSearchStores/xyz/documents/d1"],
            )
        },
    )
    save_state(state_file, original)
    loaded = load_state(state_file)

    assert loaded.store_name == "fileSearchStores/xyz"
    assert loaded.articles["10"].content_hash == "deadbeef"
    assert loaded.articles["10"].document_names == ["fileSearchStores/xyz/documents/d1"]
