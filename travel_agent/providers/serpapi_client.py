"""SerpApi se baat karne wala chhota helper (Google Flights + Google Hotels).

Free plan mein mahine ki searches limited hain, isliye:
- same search dobara ho to app ki memory (cache) se jawab aata hai, search kharch nahi hoti
- koi bhi galti ho to SerpApiError aata hai, jisse app sample data par chala jata hai
"""
import requests

from ..config import SERPAPI_API_KEY

SERPAPI_URL = "https://serpapi.com/search.json"
_cache: dict = {}


class SerpApiError(Exception):
    """SerpApi se data nahi mila (key missing, searches khatam, network error, koi result nahi)."""


def search(params: dict) -> dict:
    if not SERPAPI_API_KEY:
        raise SerpApiError("SERPAPI_API_KEY is missing in .env")

    key = tuple(sorted(params.items()))
    if key in _cache:
        return _cache[key]

    try:
        response = requests.get(SERPAPI_URL, params={**params, "api_key": SERPAPI_API_KEY}, timeout=40)
        data = response.json()
    except requests.RequestException as e:
        raise SerpApiError(f"network error: {type(e).__name__}") from e
    except ValueError as e:
        raise SerpApiError(f"invalid response (HTTP {response.status_code})") from e

    if response.status_code != 200 or data.get("error"):
        raise SerpApiError(data.get("error") or f"HTTP {response.status_code}")

    _cache[key] = data
    return data