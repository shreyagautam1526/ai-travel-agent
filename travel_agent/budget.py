"""Budget ke hisaab se flight + hotel chunna. Yeh plain Python hai (LLM nahi),
taaki paison ka hisaab hamesha sahi rahe."""
import math
from datetime import date

from .texts import t

# Per person per day: khaana + local transport + entry tickets (rough estimate)
DAILY_SPEND = {"budget": 1200, "mid": 2000, "premium": 3500, "luxury": 6000}
MIN_REVIEWS = 50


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
    warnings: list[dict] = []   # codes; message user ki bhasha mein texts.py se banta hai

    if not flights.get("outbound") or not flights.get("return"):
        raise ValueError("no_flights")
    out_f, ret_f = _pick_flight(flights["outbound"]), _pick_flight(flights["return"])
    flight_cost = (out_f["price_per_person"] + ret_f["price_per_person"]) * travelers
    if flight_cost > budget:
        warnings.append({"code": "flights_over_budget", "flights": flight_cost, "budget": budget})

    days = nights + 1                       # pehla aur aakhri din dono gine jaate hain
    # Rozana ka kharcha: hotel type ke hisaab se. Type na bataya ho to "mid", lekin budget tight ho
    # (flights + mid kharcha + sabse sasta hotel bhi budget se upar) to "budget" rate.
    daily_tier = tier
    if not daily_tier:
        cheapest_stay = min(h["price_per_night"] for h in hotels) * nights * rooms if hotels else 0
        mid_total = flight_cost + DAILY_SPEND["mid"] * travelers * days + cheapest_stay
        daily_tier = "mid" if mid_total <= budget else "budget"
    daily_rate = DAILY_SPEND[daily_tier]
    daily_cost = daily_rate * travelers * days

    candidates = [h for h in hotels if h["tier"] == tier] if tier else hotels
    candidates = candidates or hotels
    if not tier:
        # Hotel type na bataya ho to asli hotels pehle (vacation rental / 1 RK nahi)
        candidates = [h for h in candidates if h.get("kind", "hotel") == "hotel"] or candidates
    room_budget = budget - flight_cost - daily_cost
    affordable = [h for h in candidates if h["price_per_night"] * nights * rooms <= room_budget]
    # 3 reviews wali 5.0 rating par bharosa nahi; kaafi reviews wale hotels ko pehle rakho
    affordable = [h for h in affordable if h.get("reviews", 0) >= MIN_REVIEWS] or affordable
    if affordable:
        # Budget mein fit hone wala sabse achha rated hotel
        hotel = max(affordable, key=lambda h: (h["rating"], -h["price_per_night"]))
    else:
        hotel = min(candidates, key=lambda h: h["price_per_night"])
        warnings.append({"code": "no_hotel_fit"})
    hotel_cost = hotel["price_per_night"] * nights * rooms

    total = flight_cost + hotel_cost + daily_cost
    if total > budget:
        warnings.append({"code": "over_budget", "total": total, "budget": budget, "over": total - budget})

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
        "daily": {"rate": daily_rate, "travelers": travelers, "days": days, "tier": daily_tier},
        "warnings": warnings,
    }


def warning_texts(sel: dict, language=None) -> list[str]:
    """Warning codes ko user ki bhasha ke message mein badlo."""
    return [t(w["code"], language, **{k: v for k, v in w.items() if k != "code"}) for w in sel["warnings"]]


def format_summary(sel: dict, language=None) -> str:
    """Plan ka text summary (CLI ke liye; web app cards dikhata hai)."""
    L = lambda key, **kw: t(key, language, **kw)
    o, r, h, c = sel["outbound"], sel["return"], sel["hotel"], sel["costs"]
    stops = lambda f: L("nonstop") if f["stops"] == 0 else L("stops", n=f["stops"])
    lines = [
        f"### {L('s_flights')}",
        f"- **{L('s_outbound')}:** {o['airline']} {o['flight_no']}, {o['from']} → {o['to']}, "
        f"{o['depart']} ({stops(o)}), ₹{o['price_per_person']:,}/{L('per_person')}",
        f"- **{L('s_return')}:** {r['airline']} {r['flight_no']}, {r['from']} → {r['to']}, "
        f"{r['depart']} ({stops(r)}), ₹{r['price_per_person']:,}/{L('per_person')}",
        "",
        f"### {L('s_hotel')}",
        f"- **{h['name']}** ({h['tier']}"
        + (f", ⭐ {h['rating']}" if h.get("rating") else "") + ")"
        + (f", {h['area']}" if h.get("area") else "")
        + f", ₹{h['price_per_night']:,}/{L('per_night')} × {sel['nights']} {L('nights')} × {sel['rooms']} {L('rooms')}"
        + (f" · [website]({h['link']})" if h.get("link") else ""),
        "",
        f"### {L('s_costs')}",
        f"| {L('s_item')} | {L('s_amount')} |",
        "|---|---|",
        f"| {L('s_flights_row', travelers=sel['travelers'])} | ₹{c['flights']:,} |",
        f"| {L('s_hotel_row')} | ₹{c['hotel']:,} |",
        f"| {L('s_daily_row')} | ₹{c['food_local_transport_tickets']:,} |",
        f"| **{L('s_total')}** | **₹{c['total']:,}** |",
        f"| {L('s_budget')} | ₹{c['budget']:,} |",
    ]
    for w in warning_texts(sel, language):
        lines.append(f"\n⚠️ {w}")
    for n in sel.get("route_notes", []) + sel.get("data_notes", []):
        lines.append(f"\nℹ️ {n}")
    if sel.get("live_data"):
        lines.append(f"\n✅ {L('live_data')}")
    return "\n".join(lines)