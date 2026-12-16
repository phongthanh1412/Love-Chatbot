"""Daily scrape-clean-delta-upload job for OptiBot Mini-Clone."""

import argparse
from datetime import datetime, timezone
import logging
from pathlib import Path
import sys

from src.chunker import chunk_article
from src.cleaner import CleanedArticle, normalize_article
from src.config import Settings, load_settings
from src.scraper import ZendeskScraper
from src.state import ArticleState, detect_delta, load_state, save_state
from src.uploader import GeminiVectorUploader


def setup_logging(logs_dir: Path) -> logging.Logger:
    """Configure console and file logging."""
    logs_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    run_log = logs_dir / f"sync_{timestamp}.log"
    latest_log = logs_dir / "latest.log"

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%SZ",
    )

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.handlers.clear()

    for handler in (
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(run_log, encoding="utf-8"),
        logging.FileHandler(latest_log, mode="w", encoding="utf-8"),
    ):
        handler.setFormatter(formatter)
        root.addHandler(handler)

    return logging.getLogger("optibot.sync")


def write_markdown_file(articles_dir: Path, article: CleanedArticle) -> Path:
    """Save normalized Markdown article as <slug>.md."""
    articles_dir.mkdir(parents=True, exist_ok=True)
    file_path = articles_dir / f"{article.slug}.md"
    file_path.write_text(article.markdown, encoding="utf-8")
    return file_path


def run_sync(settings: Settings) -> int:
    """Execute one full scrape -> clean -> delta detect -> upload cycle."""
    logger = setup_logging(settings.logs_dir)
    logger.info(
        "Starting OptiSigns KB sync (base_url=%s, max_articles=%d, dry_run=%s)",
        settings.base_url,
        settings.max_articles,
        settings.dry_run,
    )

    scraper = ZendeskScraper(base_url=settings.base_url, locale=settings.locale)
    raw_articles = scraper.fetch_articles(max_articles=settings.max_articles)
    if not raw_articles:
        logger.warning("No articles fetched from %s.", settings.base_url)
        return 0

    cleaned_articles = [normalize_article(raw) for raw in raw_articles]
    article_paths = {
        article.article_id: write_markdown_file(settings.articles_dir, article)
        for article in cleaned_articles
    }
    logger.info("Normalized and saved %d Markdown files to %s.", len(cleaned_articles), settings.articles_dir)

    state = load_state(settings.state_file)
    plan = detect_delta(cleaned_articles, state)

    logger.info(
        "Delta detected: added=%d, updated=%d, skipped=%d",
        len(plan.added),
        len(plan.updated),
        len(plan.skipped),
    )

    files_embedded = 0
    chunks_embedded = 0
    store_name = settings.store_name or state.store_name

    delta_items = [("added", a) for a in plan.added] + [("updated", a) for a in plan.updated]

    if not settings.dry_run:
        uploader = GeminiVectorUploader(api_key=settings.api_key)
        store_name = uploader.ensure_store(
            store_name=store_name,
            display_name=settings.store_display_name,
        )
        state.store_name = store_name

        for action, article in delta_items:
            key = str(article.article_id)
            if action == "updated":
                old_state = state.articles.get(key)
                if old_state and old_state.document_names:
                    uploader.delete_documents(old_state.document_names)

            chunks = chunk_article(
                article,
                chunk_size=settings.chunk_size,
                chunk_overlap=settings.chunk_overlap,
            )
            file_path = article_paths[article.article_id]
            doc_names = uploader.upload_markdown_file(
                store_name=store_name,
                file_path=file_path,
                article=article,
            )

            state.articles[key] = ArticleState(
                slug=article.slug,
                title=article.title,
                html_url=article.html_url,
                updated_at=article.updated_at,
                content_hash=article.content_hash,
                document_names=doc_names,
            )
            files_embedded += 1
            chunks_embedded += len(chunks)
            logger.info(
                "[%s] Uploaded %s.md (%d chunks) -> %s",
                action.upper(),
                article.slug,
                len(chunks),
                doc_names,
            )

        state.last_run_at = datetime.now(timezone.utc).isoformat()
        save_state(settings.state_file, state)
    else:
        for action, article in delta_items:
            chunks = chunk_article(
                article,
                chunk_size=settings.chunk_size,
                chunk_overlap=settings.chunk_overlap,
            )
            files_embedded += 1
            chunks_embedded += len(chunks)
            logger.info(
                "[DRY-RUN %s] %s.md (%d chunks)",
                action.upper(),
                article.slug,
                len(chunks),
            )

    logger.info(
        "Sync complete | scraped=%d | added=%d | updated=%d | skipped=%d | files_embedded=%d | chunks_embedded=%d | store=%s",
        len(cleaned_articles),
        len(plan.added),
        len(plan.updated),
        len(plan.skipped),
        files_embedded,
        chunks_embedded,
        store_name or "(dry-run)",
    )
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="OptiBot Mini-Clone daily sync job")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Scrape, clean, and compute delta without uploading to Gemini API",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    settings = load_settings()
    if args.dry_run:
        settings = Settings(**{**settings.__dict__, "dry_run": True})
    return run_sync(settings)


if __name__ == "__main__":
    sys.exit(main())
