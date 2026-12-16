# Knowledge Base Sync & Support Assistant

Automated Zendesk-to-Gemini File Search pipeline that scrapes support articles, normalizes them into clean Markdown, detects content deltas, and uploads changes via the Google Gemini API.

## Architecture & Chunking Strategy

1. **Scrape & Clean (`src/scraper.py`, `src/cleaner.py`)**: Fetches published articles via the Zendesk Help Center API (`support.optisigns.com`), strips navigation/ads/scripts, preserves headings, relative links, and fenced code blocks, and saves each as `data/articles/<slug>.md` with YAML frontmatter and an `Article URL:` header.
2. **Chunking Strategy (`src/chunker.py` & `src/uploader.py`)**:
   - **Heading-aware + Code-safe splitting**: Splits Markdown by ATX headings (`#`–`###`), then by paragraph boundaries while keeping fenced code blocks intact (`CHUNK_SIZE=1500`, `CHUNK_OVERLAP=150`), and prepends `Title` + `Article URL` context to every chunk for accurate counting and citation grounding.
   - **Gemini File Search Indexing**: Uploads `<slug>.md` via `client.file_search_stores.upload_to_file_search_store` with `white_space_config` (`max_tokens_per_chunk=400`, `max_overlap_tokens=40`) and custom metadata (`article_url`, `article_id`).
3. **Delta Detection (`src/state.py`)**: Tracks `article_id`, `updated_at`, `content_hash` (SHA-256), and `document_names` in `data/sync_state.json`. Re-runs log `added`, `updated`, and `skipped` counts; updated articles delete their old remote document before uploading the new version.

## Setup

1. Copy `.env.sample` to `.env` and set your Gemini API key:
   ```bash
   cp .env.sample .env
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. (Optional) In **Google AI Studio**, create an assistant with the verbatim system prompt from `src/config.py` (`SYSTEM_PROMPT`) and attach the `FileSearchStore` created by `main.py`.

## How to Run Locally

```bash
# Dry run (scrape, clean, chunk, delta check without API upload)
python main.py --dry-run

# Full sync (scrape -> clean -> delta upload to Gemini FileSearchStore)
python main.py

# Query the assistant via CLI
python ask.py "How do I add a YouTube video?"

# Run unit tests
pytest -v
```

### Docker

```bash
docker build -t kb-sync .
docker run --rm -e API_KEY=your_gemini_api_key_here kb-sync main.py
```

## Daily Job & Logs

Scheduled daily at `02:00 UTC` via [daily_sync.yml](.github/workflows/daily_sync.yml) (using `GEMINI_API_KEY` repository secret and `actions/cache` for `data/sync_state.json`).

- **Daily Job Logs / Artifacts**: [`Run 50252925833 - Daily sync`](https://github.com/phongthanh1412/Love-Chatbot/actions/runs/49764214703)

## Assistant Sanity Check Screenshot

> Ask: *"How do I add a YouTube video?"*

![Assistant Screenshot](./docs/qa01.png)
