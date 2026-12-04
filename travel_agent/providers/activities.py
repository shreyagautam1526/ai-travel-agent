"""Destination ki famous ghoomne ki jagahein.
- provider "serpapi": Google ka "Top sights" (naam, rating, reviews, description, photo, entry fee)
- backup: neeche ki chhoti built-in list (kuch shehron ke liye)
- dono na milein: khaali list, aur planner (LLM) khud popular jagahein suggest karta hai
"""
from .serpapi_client import SerpApiError, search

MAX_PLACES = 10

PLACES = {
    "goa": [
        ("Baga & Calangute Beach", ["beaches", "nightlife"]),
        ("Fort Aguada", ["history", "sightseeing"]),
        ("Old Goa churches (Basilica of Bom Jesus)", ["history", "culture"]),
        ("Dudhsagar Falls", ["nature", "trekking"]),
        ("Anjuna flea market", ["shopping"]),
        ("Palolem Beach kayaking", ["beaches", "adventure"]),
        ("Fontainhas Latin Quarter walk", ["culture", "food"]),
        ("Spice plantation tour", ["nature", "food"]),
    ],
    "jaipur": [
        ("Amber Fort", ["history", "sightseeing"]),
        ("City Palace & Jantar Mantar", ["history", "culture"]),
        ("Hawa Mahal", ["history", "sightseeing"]),
        ("Johari & Bapu Bazaar", ["shopping"]),
        ("Nahargarh Fort sunset", ["sightseeing", "nature"]),
        ("Chokhi Dhani dinner", ["food", "culture"]),
    ],
    "manali": [
        ("Solang Valley", ["adventure", "nature"]),
        ("Hadimba Temple", ["culture", "history"]),
        ("Old Manali cafes", ["food", "nightlife"]),
        ("Jogini Falls trek", ["trekking", "nature"]),
        ("Atal Tunnel & Sissu", ["sightseeing", "nature"]),
        ("Mall Road", ["shopping"]),
    ],
    "udaipur": [
        ("City Palace", ["history", "sightseeing"]),
        ("Lake Pichola boat ride", ["sightseeing", "nature"]),
        ("Bagore Ki Haveli dance show", ["culture"]),
        ("Sajjangarh (Monsoon Palace)", ["history", "nature"]),
        ("Hathi Pol market", ["shopping"]),
    ],
    "kochi": [
        ("Fort Kochi & Chinese fishing nets", ["history", "sightseeing"]),
        ("Mattancherry Palace & Jew Town", ["history", "shopping"]),
        ("Kathakali show", ["culture"]),
        ("Alleppey backwater houseboat (day trip)", ["nature"]),
        ("Kerala seafood at Fort Kochi", ["food"]),
    ],
}

# Interest -> description mein aane wale shabd (Google ki jagahon ko interests se milane ke liye)
INTEREST_WORDS = {
    "beaches": ["beach", "coast", "sea"],
    "food": ["food", "market", "cafe", "restaurant", "street"],
    "nature": ["lake", "valley", "falls", "waterfall", "garden", "park", "hill", "river", "forest", "view"],
    "trekking": ["trek", "trail", "hike", "peak", "pass"],
    "adventure": ["paragliding", "rafting", "adventure", "skiing", "zip", "kayak"],
    "history": ["fort", "palace", "temple", "museum", "historic", "heritage", "monastery", "church", "tomb"],
    "culture": ["temple", "monastery", "museum", "culture", "church", "mosque", "gurudwara", "art"],
    "shopping": ["market", "bazaar", "mall", "shopping", "road"],
    "nightlife": ["club", "bar", "nightlife", "party"],
}


def _matches(text: str, interests: set[str]) -> bool:
    text = text.lower()
    return any(word in text for i in interests for word in INTEREST_WORDS.get(i, [i]))


def _parse_top_sights(data: dict, interests: set[str]) -> list[dict]:
    places = []
    for s in ((data.get("top_sights") or {}).get("sights") or [])[:MAX_PLACES]:
        if not s.get("title"):
            continue
        text = f"{s.get('title', '')} {s.get('description', '')}"
        places.append({
            "name": s["title"],
            "description": s.get("description", ""),
            "rating": s.get("rating"),
            "reviews": s.get("reviews"),
            "price": s.get("price", ""),
            "thumbnail": s.get("thumbnail", ""),
            "link": s.get("link", ""),
            "match": _matches(text, interests),
            "source": "google",
        })
    return places


def search_activities(prefs: dict, provider: str = "mock") -> list[dict]:
    """Famous jagahein; user ki interests se milne wali pehle."""
    interests = {i.lower() for i in prefs.get("interests") or []}
    places = []
    if provider == "serpapi":
        try:
            data = search({"engine": "google", "q": f"top sights in {prefs['destination']}",
                           "gl": "in", "hl": "en"})
            places = _parse_top_sights(data, interests)
        except SerpApiError:
            places = []                 # backup list neeche
    if not places:
        built_in = PLACES.get(prefs["destination"].strip().lower(), [])
        places = [{"name": n, "tags": tags, "match": bool(interests & set(tags)), "source": "built-in"}
                  for n, tags in built_in]
    return sorted(places, key=lambda p: not p["match"])  # matching wale pehle (baaki order wahi)