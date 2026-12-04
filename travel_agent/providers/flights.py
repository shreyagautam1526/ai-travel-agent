"""Flight search aur booking.
- provider "serpapi": Google Flights ka asli data (SerpApi se)
- provider "mock": sample data
Asli data na mile to apne aap sample data par chala jata hai. Booking hamesha simulated hai."""
import string
from datetime import datetime, timedelta

from . import first_code, is_iata, nearby_hub, seeded_rng, to_code
from .serpapi_client import SerpApiError, search

AIRLINES = [
    ("IndiGo", "6E"), ("Air India", "AI"), ("Akasa Air", "QP"),
    ("SpiceJet", "SG"), ("Air India Express", "IX"),
]


# ---------------------------------------------------------------- sample data
def _mock_search(origin: str, destination: str, day: str) -> list[dict]:
    rng = seeded_rng("flight", origin, destination, day)
    o, d = first_code(to_code(origin)), first_code(to_code(destination))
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


# ---------------------------------------------------------------- asli data (Google Flights)
def _parse_google_flights(data: dict) -> list[dict]:
    offers = []
    for item in (data.get("best_flights") or []) + (data.get("other_flights") or []):
        segments = item.get("flights") or []
        price = item.get("price")
        if not segments or not isinstance(price, (int, float)):
            continue
        first, last = segments[0], segments[-1]
        airlines = list(dict.fromkeys(s.get("airline", "") for s in segments))
        offers.append({
            "offer_id": f"gf_{first['departure_airport']['id']}{last['arrival_airport']['id']}"
                        f"_{first['departure_airport']['time']}_{first.get('flight_number', '')}",
            "airline": " + ".join(a for a in airlines if a),
            "flight_no": first.get("flight_number", ""),
            "from": first["departure_airport"]["id"],
            "to": last["arrival_airport"]["id"],
            "depart": first["departure_airport"]["time"],
            "arrive": last["arrival_airport"]["time"],
            "duration_min": item.get("total_duration") or sum(s.get("duration", 0) for s in segments),
            "stops": len(item.get("layovers") or []),
            "price_per_person": int(price),
            "currency": "INR",
        })
    return sorted(offers, key=lambda f: f["price_per_person"])


def _google_flights_one_way(origin_code: str, dest_code: str, day: str) -> list[dict]:
    if not (is_iata(origin_code) and is_iata(dest_code)):
        raise SerpApiError("airport code not understood")
    data = search({
        "engine": "google_flights",
        "type": "2",              # one way (jaane aur wapsi ki alag search)
        "departure_id": origin_code,
        "arrival_id": dest_code,
        "outbound_date": day,
        "adults": "1",            # 1 adult = price pakka per person; total budget.py mein banta hai
        "currency": "INR",
        "gl": "in",
        "hl": "en",
    })
    offers = _parse_google_flights(data)
    if not offers:
        raise SerpApiError(f"no flights found for {origin_code} → {dest_code}")
    return offers


# ---------------------------------------------------------------- public functions
def _live_round_trip(o: str, d: str, prefs: dict) -> dict:
    return {
        "outbound": _google_flights_one_way(o, d, prefs["start_date"]),
        "return": _google_flights_one_way(d, o, prefs["end_date"]),
        "source": "live",
        "note": "",
    }


def search_round_trip(prefs: dict, provider: str = "mock") -> dict:
    """Returns {"outbound": [...], "return": [...], "source": "live"/"sample", "note": str, "via": dict}
    note = asli data na milne ki wajah (khaali = asli data mila).
    via  = chhote airport se flight na milne par jo bade airport use hue (jaise Agra -> Delhi)."""
    note = ""
    if provider == "serpapi":
        o = to_code(prefs["origin"], prefs.get("origin_airport"))
        d = to_code(prefs["destination"], prefs.get("destination_airport"))
        try:
            return _live_round_trip(o, d, prefs)
        except SerpApiError as e:
            note = str(e)
        # Chhote airport (jaise Agra, Himachal) se flight nahi mili: paas ke bade airport se try karo
        o2, d2 = nearby_hub(o) or o, nearby_hub(d) or d
        if (o2, d2) != (o, d):
            try:
                result = _live_round_trip(o2, d2, prefs)
                result["via"] = {"from": o, "to": d, "new_from": o2, "new_to": d2}
                return result
            except SerpApiError as e:
                note = str(e)
    return {
        "outbound": _mock_search(prefs["origin"], prefs["destination"], prefs["start_date"]),
        "return": _mock_search(prefs["destination"], prefs["origin"], prefs["end_date"]),
        "source": "sample",
        "note": note,
    }


def book_flights(offers: list[dict], travelers: int, provider: str = "mock") -> dict:
    """Simulated booking: asli ticket ke liye airline/travel business account chahiye."""
    rng = seeded_rng("pnr", *[o["offer_id"] for o in offers], travelers)
    pnr = "".join(rng.choices(string.ascii_uppercase + string.digits, k=6))
    return {"pnr": pnr, "status": "confirmed", "simulated": True}