"""Flight search aur booking. Abhi mock data; stage 2 mein Duffel API lagayenge."""
import string
from datetime import datetime, timedelta

from . import seeded_rng, to_code

AIRLINES = [
    ("IndiGo", "6E"), ("Air India", "AI"), ("Akasa Air", "QP"),
    ("SpiceJet", "SG"), ("Air India Express", "IX"),
]


def _mock_search(origin: str, destination: str, day: str) -> list[dict]:
    rng = seeded_rng("flight", origin, destination, day)
    o, d = to_code(origin), to_code(destination)
    base = rng.randint(3500, 9000)
    offers = []
    for i in range(6):
        name, code = rng.choice(AIRLINES)
        dep = datetime.fromisoformat(day).replace(
            hour=rng.choice([5, 6, 7, 9, 11, 13, 15, 17, 19, 21]),
            minute=rng.choice([0, 10, 25, 40, 55]),
        )
        stops = 0 if rng.random() < 0.7 else 1
        duration = rng.randint(110, 200) + (rng.randint(90, 180) if stops else 0)
        price = int(base * rng.uniform(0.8, 1.5) * (0.85 if stops else 1.0)) // 10 * 10
        offers.append({
            "offer_id": f"mock_{o}{d}_{day}_{i}",
            "airline": name,
            "flight_no": f"{code}-{rng.randint(100, 999)}",
            "from": o,
            "to": d,
            "depart": dep.strftime("%Y-%m-%d %H:%M"),
            "arrive": (dep + timedelta(minutes=duration)).strftime("%Y-%m-%d %H:%M"),
            "duration_min": duration,
            "stops": stops,
            "price_per_person": price,
            "currency": "INR",
        })
    return sorted(offers, key=lambda f: f["price_per_person"])


def search_round_trip(prefs: dict, provider: str = "mock") -> dict:
    if provider != "mock":
        raise NotImplementedError("Duffel integration stage 2 mein add hoga.")
    return {
        "outbound": _mock_search(prefs["origin"], prefs["destination"], prefs["start_date"]),
        "return": _mock_search(prefs["destination"], prefs["origin"], prefs["end_date"]),
    }


def book_flights(offers: list[dict], travelers: int, provider: str = "mock") -> dict:
    if provider != "mock":
        raise NotImplementedError("Duffel booking stage 2 mein add hoga.")
    rng = seeded_rng("pnr", *[o["offer_id"] for o in offers], travelers)
    pnr = "".join(rng.choices(string.ascii_uppercase + string.digits, k=6))
    return {"pnr": pnr, "status": "confirmed", "mock": True}