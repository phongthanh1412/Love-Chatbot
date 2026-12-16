"""Configuration management for OptiBot Mini-Clone."""

from dataclasses import dataclass
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

SYSTEM_PROMPT = """You are OptiBot, the customer-support bot for OptiSigns.com.
• Tone: helpful, factual, concise.
• Only answer using the uploaded docs.
• Max 5 bullet points; else link to the doc.
• Cite up to 3 "Article URL:" lines per reply."""


@dataclass(frozen=True)
class Settings:
    """Application settings loaded from environment variables."""

    api_key: str
    base_url: str = "https://support.optisigns.com"
    locale: str = "en-us"
    max_articles: int = 40
    store_name: str = ""
    store_display_name: str = "optisigns-support-kb"
    gemini_model: str = "gemini-3.5-flash-lite"
    data_dir: Path = Path("data")
    articles_dir: Path = Path("data/articles")
    state_file: Path = Path("data/sync_state.json")
    logs_dir: Path = Path("logs")
    chunk_size: int = 1500
    chunk_overlap: int = 150
    dry_run: bool = False


def load_settings() -> Settings:
    """Load settings from environment variables with sensible defaults."""
    api_key = (
        os.getenv("GEMINI_API_KEY")
        or os.getenv("GOOGLE_API_KEY")
        or os.getenv("API_KEY")
        or ""
    ).strip()

    data_dir = Path(os.getenv("DATA_DIR", "data"))
    articles_dir = Path(os.getenv("ARTICLES_DIR", str(data_dir / "articles")))
    state_file = Path(os.getenv("STATE_FILE", str(data_dir / "sync_state.json")))
    logs_dir = Path(os.getenv("LOGS_DIR", "logs"))

    return Settings(
        api_key=api_key,
        base_url=os.getenv("OPTISIGNS_BASE_URL", "https://support.optisigns.com").rstrip("/"),
        locale=os.getenv("ZENDESK_LOCALE", "en-us"),
        max_articles=int(os.getenv("MAX_ARTICLES", "40")),
        store_name=os.getenv("FILE_SEARCH_STORE_NAME", "").strip(),
        store_display_name=os.getenv("STORE_DISPLAY_NAME", "optisigns-support-kb").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip(),
        data_dir=data_dir,
        articles_dir=articles_dir,
        state_file=state_file,
        logs_dir=logs_dir,
        chunk_size=int(os.getenv("CHUNK_SIZE", "1500")),
        chunk_overlap=int(os.getenv("CHUNK_OVERLAP", "150")),
        dry_run=os.getenv("DRY_RUN", "false").lower() in ("1", "true", "yes"),
    )
