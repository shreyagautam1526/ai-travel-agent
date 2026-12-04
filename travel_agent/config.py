"""LLM aur settings. Model .env file se aata hai, taaki provider badalna aasaan rahe."""
import os
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()

TRAVEL_PROVIDER = os.getenv("TRAVEL_PROVIDER", "mock")  # "mock" ya (stage 2 mein) "duffel"


@lru_cache
def get_llm():
    from langchain.chat_models import init_chat_model

    # Examples: "openai:gpt-4o-mini", "google_genai:gemini-2.5-flash", "anthropic:claude-haiku-5-5"
    model = os.getenv("LLM_MODEL", "openai:gpt-4o-mini")
    return init_chat_model(model, temperature=0.3)