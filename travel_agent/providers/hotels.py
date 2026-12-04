"""Hotel search aur booking (mock)."""
from . import seeded_rng

TIERS = {
    "budget": (1200, 3000, ["Backpackers Inn", "Comfort Stay", "Homestay"]),
    "mid": (3000, 6500, ["Residency", "Grand Hotel", "Boutique Suites"]),
    "premium": (6500, 13000, ["Palms Resort", "Heritage Haveli", "Regency"]),
    "luxury": (13000, 30000, ["Grand Palace", "Luxury Spa Resort"]),
}


def search_hotels(prefs: dict, provider: str = "mock") -> list[dict]:
    if provider != "mock":
        raise NotImplementedError("Real hotel API stage 2 mein add hoga.")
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
                "currency": "INR",
            })
    return hotels


def book_hotel(hotel: dict, nights: int, rooms: int, provider: str = "mock") -> dict:
    if provider != "mock":
        raise NotImplementedError("Hotel booking stage 2 mein add hoga.")
    rng = seeded_rng("hotelconf", hotel["hotel_id"], nights, rooms)
    return {"confirmation": f"HTL{rng.randint(100000, 999999)}", "status": "confirmed", "mock": True}