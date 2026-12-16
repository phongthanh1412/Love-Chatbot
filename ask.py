"""CLI helper to query the OptiBot Gemini assistant with File Search."""

import argparse
import sys
from google import genai
from google.genai import types

from src.config import SYSTEM_PROMPT, load_settings
from src.state import load_state


def ask_optibot(question: str) -> str:
    """Query Gemini with the OptiBot system prompt and FileSearchStore."""
    settings = load_settings()
    if not settings.api_key:
        raise ValueError("Missing API key. Set GEMINI_API_KEY, GOOGLE_API_KEY, or API_KEY.")

    store_name = settings.store_name
    if not store_name:
        state = load_state(settings.state_file)
        store_name = state.store_name

    if not store_name:
        raise ValueError(
            "No FileSearchStore found. Run `python main.py` first or set FILE_SEARCH_STORE_NAME."
        )

    client = genai.Client(api_key=settings.api_key)
    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=question,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            tools=[
                {
                    "file_search": {
                        "file_search_store_names": [store_name],
                    }
                }
            ],
        ),
    )
    return response.text or ""


def main() -> int:
    parser = argparse.ArgumentParser(description="Ask OptiBot a support question")
    parser.add_argument(
        "question",
        nargs="?",
        default="How do I add a YouTube video?",
        help="Question to ask OptiBot",
    )
    args = parser.parse_args()
    answer = ask_optibot(args.question)
    print(answer)
    return 0


if __name__ == "__main__":
    sys.exit(main())
