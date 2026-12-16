"""Zendesk Help Center API scraper for support.optisigns.com."""

from dataclasses import dataclass, field
import logging
import time
from typing import List, Optional
import requests

logger = logging.getLogger(__name__)


@dataclass
class RawArticle:
    """Raw article payload fetched from Zendesk Help Center API."""

    article_id: int
    title: str
    html_url: str
    body_html: str
    updated_at: str
    section_id: Optional[int] = None
    label_names: List[str] = field(default_factory=list)


class ZendeskScraper:
    """Fetches published articles from a Zendesk Help Center instance."""

    def __init__(
        self,
        base_url: str = "https://support.optisigns.com",
        locale: str = "en-us",
        timeout: int = 20,
        max_retries: int = 3,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.locale = locale
        self.timeout = timeout
        self.max_retries = max_retries
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": "OptiBot-MiniClone/1.0 (+https://github.com)",
                "Accept": "application/json",
            }
        )

    def _get_json(self, url: str, params: Optional[dict] = None) -> dict:
        """Perform GET request with basic retry/backoff for transient errors."""
        last_error: Optional[Exception] = None
        for attempt in range(1, self.max_retries + 1):
            try:
                resp = self.session.get(url, params=params, timeout=self.timeout)
                if resp.status_code in (429, 500, 502, 503, 504):
                    wait = 2 ** attempt
                    logger.warning(
                        "HTTP %s from %s; retrying in %ss (attempt %s/%s)",
                        resp.status_code,
                        url,
                        wait,
                        attempt,
                        self.max_retries,
                    )
                    time.sleep(wait)
                    continue
                resp.raise_for_status()
                return resp.json()
            except requests.RequestException as exc:
                last_error = exc
                if attempt < self.max_retries:
                    time.sleep(2 ** attempt)
        raise RuntimeError(f"Failed to fetch {url} after {self.max_retries} attempts: {last_error}")

    def fetch_articles(self, max_articles: int = 40) -> List[RawArticle]:
        """Fetch up to `max_articles` published articles (0 = fetch all)."""
        articles: List[RawArticle] = []
        next_url: Optional[str] = (
            f"{self.base_url}/api/v2/help_center/{self.locale}/articles.json"
        )
        params: Optional[dict] = {"per_page": 100}

        while next_url:
            data = self._get_json(next_url, params=params)
            params = None  # next_page already includes query parameters

            for item in data.get("articles", []):
                if item.get("draft") or not item.get("body"):
                    continue

                articles.append(
                    RawArticle(
                        article_id=int(item["id"]),
                        title=(item.get("title") or "").strip() or f"Article {item['id']}",
                        html_url=(item.get("html_url") or "").strip(),
                        body_html=item.get("body") or "",
                        updated_at=(item.get("updated_at") or "").strip(),
                        section_id=item.get("section_id"),
                        label_names=item.get("label_names") or [],
                    )
                )

                if max_articles > 0 and len(articles) >= max_articles:
                    logger.info("Reached max_articles=%d limit.", max_articles)
                    return articles

            next_url = data.get("next_page")

        logger.info("Fetched %d published articles from %s.", len(articles), self.base_url)
        return articles
