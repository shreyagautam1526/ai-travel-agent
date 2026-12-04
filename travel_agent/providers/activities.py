"""Activities / places. Abhi ek chhota built-in list; baad mein Google Places API lagayenge."""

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


def search_activities(prefs: dict) -> list[dict]:
    key = prefs["destination"].strip().lower()
    places = PLACES.get(key)
    if not places:
        # Unknown city: LLM khud popular places suggest karega
        return []
    interests = {i.lower() for i in prefs.get("interests") or []}
    items = [{"name": n, "tags": t, "match": bool(interests & set(t))} for n, t in places]
    return sorted(items, key=lambda a: not a["match"])  # matching wale pehle