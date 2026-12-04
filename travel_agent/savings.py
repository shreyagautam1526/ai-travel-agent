"""Budget se zyada hone par "budget mein kaise laayein" ke suggestions.
Sab hisaab plain Python mein hai (LLM nahi), taaki numbers sahi rahein.

Teen tareeke:
1. budget_style  - budget hotel + budget rozana kharcha (ek click mein apply)
2. fewer_days    - trip 1 raat chhota (ek click mein apply)
3. ground        - flight ki jagah train/bus. Iska kiraya sirf ANDAZA hai (doori se), kyunki train/bus
                   ka bharosemand free data nahi mila. User ko IRCTC / redBus ke links diye jaate hain.
"""
import math
from datetime import date, timedelta

from .budget import DAILY_SPEND
from .providers import first_code, to_code

# Airports ki location (lat, lon) - sirf doori ka andaza lagane ke liye
AIRPORT_COORDS = {
    "DEL": (28.56, 77.10), "BOM": (19.09, 72.87), "BLR": (13.20, 77.71), "GOI": (15.38, 73.83),
    "GOX": (15.74, 73.86), "MAA": (12.99, 80.17), "CCU": (22.65, 88.45), "HYD": (17.24, 78.43),
    "JAI": (26.82, 75.81), "UDR": (24.62, 73.90), "COK": (10.15, 76.40), "PNQ": (18.58, 73.92),
    "AMD": (23.07, 72.63), "LKO": (26.76, 80.89), "KUU": (31.88, 77.15), "SXR": (33.99, 74.77),
    "IXL": (34.14, 77.55), "VNS": (25.45, 82.86), "ATQ": (31.71, 74.80), "AGR": (27.16, 77.96),
    "SLV": (31.08, 77.07), "DHM": (32.17, 76.26), "IXC": (30.67, 76.79), "DED": (30.19, 78.18),
    "PGH": (29.03, 79.47), "IXB": (26.68, 88.33), "PYG": (27.23, 88.59), "CJB": (11.03, 77.04),
    "MYQ": (12.23, 76.66), "JDH": (26.25, 73.05),
}
MAX_GROUND_KM = 1200           # isse lambe safar ke liye train/bus suggest nahi karte
ROAD_FACTOR = 1.3              # seedhi doori se sadak/rail ki doori lagbhag 30% zyada
FARE_PER_KM = (0.6, 2.2)       # per person, ek taraf: sasta (sleeper/bus) se mehnga (AC/Volvo) tak, rough
MIN_FARE = (300, 800)


def road_km(origin: str, destination: str):
    """Do shehron ke beech sadak ki andaza doori (km). Location pata na ho to None."""
    a = AIRPORT_COORDS.get(first_code(to_code(origin)))
    b = AIRPORT_COORDS.get(first_code(to_code(destination)))
    if not a or not b:
        return None
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    straight = 2 * 6371 * math.asin(math.sqrt(h))
    return round(straight * ROAD_FACTOR / 10) * 10


def ground_fare(km: int) -> tuple[int, int]:
    """Per person, ek taraf ka andaza kiraya (sasta, mehnga), 100 ke round number mein."""
    low = max(MIN_FARE[0], km * FARE_PER_KM[0])
    high = max(MIN_FARE[1], km * FARE_PER_KM[1])
    return int(round(low, -2)), int(round(high, -2))


def savings_options(prefs: dict, sel: dict, hotels: list[dict]) -> list[dict]:
    """Budget se upar ho to bachat ke tareeke. Har option:
    {"code", "save", "new_total", "apply": prefs jo lagane hain (ya None), ...extra values}"""
    c = sel["costs"]
    if c["total"] <= c["budget"]:
        return []
    options = []
    travelers, rooms, nights = sel["travelers"], sel["rooms"], sel["nights"]
    days = sel["daily"]["days"]

    # 1. Budget hotel + budget rozana kharcha
    budget_hotels = [h for h in hotels if h["tier"] == "budget"] or hotels
    cheapest = min(budget_hotels, key=lambda h: h["price_per_night"])
    new_cost = cheapest["price_per_night"] * nights * rooms + DAILY_SPEND["budget"] * travelers * days
    save = c["hotel"] + c["food_local_transport_tickets"] - new_cost
    if save > 0:
        options.append({"code": "budget_style", "save": save, "new_total": c["total"] - save,
                        "apply": {"hotel_type": "budget"}})

    # 2. Ek raat kam
    if nights >= 2:
        save = sel["hotel"]["price_per_night"] * rooms + sel["daily"]["rate"] * travelers
        new_end = (date.fromisoformat(prefs["end_date"]) - timedelta(days=1)).isoformat()
        options.append({"code": "fewer_days", "save": save, "new_total": c["total"] - save,
                        "apply": {"end_date": new_end}, "date": new_end})

    # 3. Flight ki jagah train/bus (sirf andaza; apply button nahi, links milte hain)
    km = road_km(prefs.get("origin", ""), prefs.get("destination", ""))
    if km and km <= MAX_GROUND_KM:
        low, high = ground_fare(km)
        save = c["flights"] - high * 2 * travelers      # mehnga andaza lekar (kam bachat maan kar)
        if save > 0:
            options.append({"code": "ground", "save": save, "new_total": c["total"] - save,
                            "apply": None, "km": km, "low": low, "high": high})

    return sorted(options, key=lambda o: -o["save"])