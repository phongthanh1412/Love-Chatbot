"""Google Gemini File Search Store uploader and document manager."""

import logging
from pathlib import Path
import time
from typing import List, Optional
from google import genai

from src.cleaner import CleanedArticle

logger = logging.getLogger(__name__)


class GeminiVectorUploader:
    """Manages FileSearchStore creation, delta uploads, and document cleanup."""

    def __init__(self, api_key: str) -> None:
        if not api_key:
            raise ValueError(
                "Missing API key. Set GEMINI_API_KEY, GOOGLE_API_KEY, or API_KEY."
            )
        self.client = genai.Client(api_key=api_key)

    def ensure_store(self, store_name: str = "", display_name: str = "optisigns-support-kb") -> str:
        """Return an existing FileSearchStore name or create a new one."""
        if store_name:
            try:
                store = self.client.file_search_stores.get(name=store_name)
                logger.info("Using existing FileSearchStore: %s", store.name)
                return store.name
            except Exception as exc:
                logger.warning(
                    "Could not fetch store %s (%s); searching by display_name.",
                    store_name,
                    exc,
                )

        for store in self.client.file_search_stores.list():
            if store.display_name == display_name:
                logger.info(
                    "Found existing FileSearchStore by display_name '%s': %s",
                    display_name,
                    store.name,
                )
                return store.name

        created = self.client.file_search_stores.create(
            config={"display_name": display_name}
        )
        logger.info("Created new FileSearchStore '%s': %s", display_name, created.name)
        return created.name

    def delete_documents(self, doc_names: List[str]) -> None:
        """Delete outdated documents from the FileSearchStore."""
        for doc_name in doc_names:
            if not doc_name:
                continue
            try:
                self.client.file_search_stores.documents.delete(
                    name=doc_name,
                    config={"force": True},
                )
                logger.info("Deleted outdated document: %s", doc_name)
            except Exception as exc:
                logger.warning("Failed to delete document %s: %s", doc_name, exc)

    def _find_document_by_display_name(
        self, store_name: str, display_name: str
    ) -> Optional[str]:
        try:
            for doc in self.client.file_search_stores.documents.list(parent=store_name):
                if getattr(doc, "display_name", None) == display_name:
                    return doc.name
        except Exception as exc:
            logger.debug("Document lookup failed for %s: %s", display_name, exc)
        return None

    def upload_markdown_file(
        self,
        store_name: str,
        file_path: Path,
        article: CleanedArticle,
        poll_interval: float = 2.0,
        timeout_seconds: float = 180.0,
    ) -> List[str]:
        """Upload a Markdown file to Gemini FileSearchStore and wait for indexing."""
        display_name = f"{article.slug}.md"
        operation = self.client.file_search_stores.upload_to_file_search_store(
            file=str(file_path),
            file_search_store_name=store_name,
            config={
                "display_name": display_name,
                "mime_type": "text/markdown",
                "custom_metadata": [
                    {"key": "article_url", "string_value": article.html_url},
                    {"key": "article_id", "numeric_value": article.article_id},
                ],
                "chunking_config": {
                    "white_space_config": {
                        "max_tokens_per_chunk": 400,
                        "max_overlap_tokens": 40,
                    }
                },
            },
        )

        deadline = time.monotonic() + timeout_seconds
        while not operation.done:
            if time.monotonic() > deadline:
                raise TimeoutError(
                    f"Timed out waiting for indexing of {display_name} in {store_name}"
                )
            time.sleep(poll_interval)
            operation = self.client.operations.get(operation)

        if getattr(operation, "error", None):
            raise RuntimeError(
                f"Upload operation failed for {display_name}: {operation.error}"
            )

        doc_name = None
        response = getattr(operation, "response", None)
        if response is not None:
            doc_name = getattr(response, "document_name", None) or getattr(
                response, "name", None
            )

        if not doc_name:
            doc_name = self._find_document_by_display_name(store_name, display_name)

        return [doc_name] if doc_name else []
