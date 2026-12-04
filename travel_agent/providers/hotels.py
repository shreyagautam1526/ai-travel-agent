"""Hotel search aur booking.
- provider "serpapi": Google Hotels ka asli data (SerpApi se)
- provider "mock": sample data
Asli data na mile to apne aap sample data par chala jata hai. Booking hamesha simulated hai."""
from . import seeded_rng
from .serpapi_client import SerpApiError, search

TIERS = {
    "budget": (1200, 3000, ["Backpackers Inn", "Comfort Stay", "Homestay"]),
    "mid": (3000, 6500, ["Residency", "Grand Hotel", "Boutique Suites"]),
    "premium": (6500, 13000, ["Palms Resort", "Heritage Haveli", "Regency"]),
    "luxury": (13000, 30000, ["Grand Palace", "Luxury Spa Resort"]),
}


# ---------------------------------------------------------------- sample data
def _mock_hotels(prefs: dict) -> list[dict]:
    city = prefs["destination"].strip().title()
    rng = seeded_rng("hotel", city, prefs["start_date"])
    hotels = []
    for tier, (lo, hi, names) in TIERS.items():
        for name in names:
            hotels.append({
                "hotel_id": f"mock_{city}_{name}".replace(" ", "_").lower(),
                "name": f"{city} {name}",
                "tier": tier,
                "price_per_night": rng.randint(lo, hi) // 50 * 50,
                "rating": round(rng.uniform(3.6, 4.8), 1),
                "area": rng.choice(["City centre", "Near beach / main market", "Quiet area", "Near airport"]),
                "free_cancellation": rng.random() < 0.6,
                "kind": "hotel",
                "reviews": rng.randint(80, 2000),
                "currency": "INR",
            })
    return hotels


# ---------------------------------------------------------------- asli data (Google Hotels)
def _tier(stars, price: int) -> str:
    """Star rating se tier; star na ho (jaise homestay) to price se andaza."""
    if isinstance(stars, int) and stars > 0:
        return "budget" if stars <= 2 else "mid" if stars == 3 else "premium" if stars == 4 else "luxury"
    return "budget" if price < 3000 else "mid" if price < 6500 else "premium" if price < 13000 else "luxury"


def _parse_google_hotels(data: dict) -> list[dict]:
    hotels = []
    for p in data.get("properties") or []:
        price = (p.get("rate_per_night") or {}).get("extracted_lowest")
        if not isinstance(price, (int, float)) or price <= 0:
            continue
        hotels.append({
            "hotel_id": p.get("property_token") or p.get("name", ""),
            "name": p.get("name", "Hotel"),
            "tier": _tier(p.get("extracted_hotel_class"), int(price)),
            "price_per_night": int(price),
            "rating": float(p.get("overall_rating") or 0),
            "area": p.get("hotel_class") or (p.get("type") or "").title(),
            "free_cancellation": False,   # Google Hotels list mein yeh info nahi aati
            "kind": (p.get("type") or "hotel").lower(),          # "hotel" ya "vacation rental"
            "reviews": int(p.get("reviews") or 0),
            "link": p.get("link", ""),
            "currency": "INR",
        })
    return hotels


def search_hotels(prefs: dict, provider: str = "mock") -> tuple[list[dict], str]:
    """Returns (hotels, note). note khaali hai to asli data mila."""
    note = ""
    if provider == "serpapi":
        try:
            data = search({
                "engine": "google_hotels",
                "q": f"hotels in {prefs['destination']}",
                "check_in_date": prefs["start_date"],
                "check_out_date": prefs["end_date"],
                "adults": "2",            # ek room mein 2 log maan kar price per room
                "currency": "INR",
                "gl": "in",
                "hl": "en",
            })
            hotels = _parse_google_hotels(data)
            if hotels:
                return hotels, ""
            note = "no results found"
        except SerpApiError as e:
            note = str(e)
    return _mock_hotels(prefs), note


def book_hotel(hotel: dict, nights: int, rooms: int, provider: str = "mock") -> dict:
    """Simulated booking."""
    rng = seeded_rng("hotelconf", hotel["hotel_id"], nights, rooms)
    return {"confirmation": f"HTL{rng.randint(100000, 999999)}", "status": "confirmed", "simulated": True}