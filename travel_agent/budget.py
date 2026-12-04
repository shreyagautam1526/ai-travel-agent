"""Budget ke hisaab se flight + hotel chunna. Yeh plain Python hai (LLM nahi),
taaki paison ka hisaab hamesha sahi rahe."""
import math
from datetime import date

# Per person per day: khaana + local transport + entry tickets (rough estimate)
DAILY_SPEND = {"budget": 1200, "mid": 2000, "premium": 3500, "luxury": 6000}


def trip_numbers(prefs: dict) -> tuple[int, int, int]:
    nights = (date.fromisoformat(prefs["end_date"]) - date.fromisoformat(prefs["start_date"])).days
    travelers = prefs.get("travelers") or 1
    rooms = math.ceil(travelers / 2)
    return nights, travelers, rooms


def _pick_flight(options: list[dict]) -> dict:
    """Sabse sasti flight; lekin agar non-stop sirf 15% tak mehngi hai to non-stop."""
    cheapest = min(options, key=lambda f: f["price_per_person"])
    nonstop = [f for f in options if f["stops"] == 0]
    if nonstop:
        best = min(nonstop, key=lambda f: f["price_per_person"])
        if best["price_per_person"] <= cheapest["price_per_person"] * 1.15:
            return best
    return cheapest


def select_options(prefs: dict, flights: dict, hotels: list[dict]) -> dict:
    nights, travelers, rooms = trip_numbers(prefs)
    budget = prefs["budget_inr"]
    tier = prefs.get("hotel_type")
    warnings: list[str] = []

    if not flights.get("outbound") or not flights.get("return"):
        raise ValueError("Is route ke liye flights nahi mili.")
    out_f, ret_f = _pick_flight(flights["outbound"]), _pick_flight(flights["return"])
    flight_cost = (out_f["price_per_person"] + ret_f["price_per_person"]) * travelers

    daily_cost = DAILY_SPEND.get(tier or "mid") * travelers * (nights + 1)

    candidates = [h for h in hotels if h["tier"] == tier] if tier else hotels
    candidates = candidates or hotels
    room_budget = budget - flight_cost - daily_cost
    affordable = [h for h in candidates if h["price_per_night"] * nights * rooms <= room_budget]
    if affordable:
        # Budget mein fit hone wala sabse achha rated hotel
        hotel = max(affordable, key=lambda h: (h["rating"], -h["price_per_night"]))
    else:
        hotel = min(candidates, key=lambda h: h["price_per_night"])
        warnings.append("Budget mein koi hotel fit nahi hua, isliye sabse sasta option liya hai.")
    hotel_cost = hotel["price_per_night"] * nights * rooms

    total = flight_cost + hotel_cost + daily_cost
    if total > budget:
        warnings.append(
            f"Estimated total ₹{total:,} aapke budget ₹{budget:,} se ₹{total - budget:,} zyada hai. "
            "Dates, hotel type ya budget badalne ka sochiye."
        )

    return {
        "outbound": out_f,
        "return": ret_f,
        "hotel": hotel,
        "nights": nights,
        "travelers": travelers,
        "rooms": rooms,
        "costs": {
            "flights": flight_cost,
            "hotel": hotel_cost,
            "food_local_transport_tickets": daily_cost,
            "total": total,
            "budget": budget,
        },
        "warnings": warnings,
    }


def format_summary(sel: dict) -> str:
    o, r, h, c = sel["outbound"], sel["return"], sel["hotel"], sel["costs"]
    stops = lambda f: "non-stop" if f["stops"] == 0 else f"{f['stops']} stop"
    lines = [
        "### ✈️ Flights",
        f"- **Jaana:** {o['airline']} {o['flight_no']}, {o['from']} → {o['to']}, "
        f"{o['depart']} ({stops(o)}), ₹{o['price_per_person']:,}/person",
        f"- **Wapsi:** {r['airline']} {r['flight_no']}, {r['from']} → {r['to']}, "
        f"{r['depart']} ({stops(r)}), ₹{r['price_per_person']:,}/person",
        "",
        "### 🏨 Hotel",
        f"- **{h['name']}** ({h['tier']}, ⭐ {h['rating']}), {h['area']}, "
        f"₹{h['price_per_night']:,}/night × {sel['nights']} nights × {sel['rooms']} room(s)"
        + (", free cancellation" if h["free_cancellation"] else ""),
        "",
        "### 💰 Estimated kharcha",
        "| Item | Amount |",
        "|---|---|",
        f"| Flights ({sel['travelers']} person) | ₹{c['flights']:,} |",
        f"| Hotel | ₹{c['hotel']:,} |",
        f"| Khaana, local transport, tickets | ₹{c['food_local_transport_tickets']:,} |",
        f"| **Total** | **₹{c['total']:,}** |",
        f"| Aapka budget | ₹{c['budget']:,} |",
    ]
    for w in sel["warnings"]:
        lines.append(f"\n⚠️ {w}")
    return "\n".join(lines)