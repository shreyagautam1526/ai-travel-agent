"""LLM aur settings. Model .env file se aata hai, taaki provider badalna aasaan rahe."""
import os
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()

TRAVEL_PROVIDER = os.getenv("TRAVEL_PROVIDER", "mock")  # "mock" (sample data) ya "serpapi" (asli data)
SERPAPI_API_KEY = os.getenv("SERPAPI_API_KEY", "")
# Public demo mein ek visitor kitni baar agent chala sakta hai (0 = koi limit nahi, local ke liye)
DEMO_MAX_ACTIONS = int(os.getenv("DEMO_MAX_ACTIONS", "0") or 0)


@lru_cache
def get_llm():
    from langchain.chat_models import init_chat_model

    # Examples: "openai:gpt-4o-mini", "google_genai:gemini-2.5-flash", "anthropic:claude-haiku-5-5"
    model = os.getenv("LLM_MODEL", "openai:gpt-4o-mini")
    return init_chat_model(model, temperature=0.3)