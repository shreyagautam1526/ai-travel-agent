"""Graph ke saare nodes. Har node ek function hai jo state leta hai aur
state ka sirf woh hissa return karta hai jo badalna hai.

Bhasha: user jis bhasha mein likhta hai (English / Hinglish / Hindi), LLM use prefs["language"]
mein likhta hai, aur agent ke saare messages usi bhasha mein jaate hain (texts.py)."""
from datetime import date
from typing import Literal

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END
from langgraph.types import Command, interrupt

from . import budget, savings
from .config import TRAVEL_PROVIDER, get_llm
from .providers import activities as activity_provider
from .providers import flights as flight_provider
from .providers import hotels as hotel_provider
from .state import REQUIRED_FIELDS, TripPrefs, TripState
from .texts import LANGUAGE_FOR_LLM, t

MAX_TRIP_NIGHTS = 30


def lang(state: TripState):
    """User ki bhasha (pata na ho to None, yaani English)."""
    return (state.get("prefs") or {}).get("language")


# ---------------------------------------------------------------- intake
# Har galti ke saath kaunsi fields dobara poochni hain
PROBLEM_FIELDS = {
    "bad_date_format": ["start_date", "end_date"],
    "past_date": ["start_date"],
    "end_before_start": ["start_date", "end_date"],
    "too_long": ["start_date", "end_date"],
    "bad_budget": ["budget_inr"],
    "same_city": ["origin", "destination"],
}


def _checks(prefs: dict) -> list[tuple[str, dict]]:
    """Dates, budget aur shehar check karo. Har galti: (message code, message ki values)."""
    found = []
    try:
        start = date.fromisoformat(prefs["start_date"]) if prefs.get("start_date") else None
        end = date.fromisoformat(prefs["end_date"]) if prefs.get("end_date") else None
    except ValueError:
        start = end = None
        found.append(("bad_date_format", {}))
    if start and start < date.today():
        found.append(("past_date", {"start": start}))
    if start and end and end <= start:
        found.append(("end_before_start", {}))
    if start and end and (end - start).days > MAX_TRIP_NIGHTS:
        found.append(("too_long", {"max_nights": MAX_TRIP_NIGHTS}))
    if prefs.get("budget_inr") is not None and prefs["budget_inr"] <= 0:
        found.append(("bad_budget", {}))
    if prefs.get("origin") and prefs.get("destination") and (
        prefs["origin"].strip().lower() == prefs["destination"].strip().lower()
    ):
        found.append(("same_city", {"city": prefs["origin"].strip().title()}))
    return found


def _validate(prefs: dict) -> list[str]:
    """Galtiyon ke messages, user ki bhasha mein."""
    return [t(code, prefs.get("language"), **values) for code, values in _checks(prefs)]


def intake(state: TripState) -> dict:
    """User ke message se preferences (aur bhasha) nikalo, purani preferences ke saath merge karo."""
    current = state.get("prefs") or {}
    if not (state.get("user_input") or "").strip():
        # Sirf preference form update hua hai (koi naya message nahi): LLM ki zaroorat nahi
        return {"prefs": current, "missing": [f for f in REQUIRED_FIELDS if not current.get(f)],
                "problems": _validate(current), "status": "intake"}
    asked = state.get("asked") or []
    context = ""
    if asked:
        # Bug fix: "Agra 25 december" jaise jawab ko usi sawaal ka jawab samjho jo poocha gaya tha
        context = (
            f"The assistant just asked the user for: {', '.join(asked)}. Read the NEW message as the "
            "answer to that question, in that order. For example, if it asked for origin and the message "
            "names one city, that city is the origin, not the destination. Do not replace a field that "
            "was not asked unless the user clearly changes it. "
        )
    extractor = get_llm().with_structured_output(TripPrefs)
    extracted: TripPrefs = extractor.invoke([
        SystemMessage(
            "You extract travel preferences from the user's message (English, Hinglish or Hindi). "
            f"Today is {date.today().isoformat()}; resolve relative dates like 'next Friday' "
            "or '15 Jan' to YYYY-MM-DD in the future. Start from the CURRENT preferences and "
            "apply only what the new message changes. Return the complete updated preferences. "
            "Never invent values the user did not give; leave them null. "
            "When origin or destination is known, also fill origin_airport and destination_airport "
            "with the 3-letter IATA code of the nearest commercial airport (e.g. Goa -> GOI, Manali -> KUU). "
            "Also set language to the language of the NEW message. "
            "Words like 'X trip', 'go to X' or 'X jaana hai' mean X is the destination; "
            "'from X' or 'X se' mean X is the origin. "
            + context
        ),
        HumanMessage(f"CURRENT preferences: {current}\n\nNEW message: {state['user_input']}"),
    ])
    new = extracted.model_dump()
    # Safety net: LLM ne koi purani value khaali (None, "" ya []) kar di ho to purani rakho.
    # Jaise "15 Jan, 60000" wale message mein interests nahi hote, par pehle wale mitne nahi chahiye.
    prefs = {**current, **{k: v for k, v in new.items() if v not in (None, "", [])}}
    prefs["travelers"] = prefs.get("travelers") or 1

    missing = [f for f in REQUIRED_FIELDS if not prefs.get(f)]
    return {"prefs": prefs, "missing": missing, "problems": _validate(prefs), "status": "intake", "asked": []}


def route_after_intake(state: TripState):
    if state.get("missing") or state.get("problems"):
        return "ask_user"
    # List return karne par teeno search nodes parallel chalte hain
    return ["search_flights", "search_hotels", "search_activities"]


def ask_user(state: TripState) -> dict:
    """Missing info ke liye graph yahan rukta hai. Is node mein sirf interrupt hai,
    kyunki resume par node shuru se dobara chalta hai (LLM call dobara nahi honi chahiye)."""
    language = lang(state)
    checks = _checks(state.get("prefs") or {})
    parts = [t(code, language, **values) for code, values in checks]
    # Missing fields + jin fields mein galti hai (jaise same city par dono shehar) -> sab poochho
    wanted = set(state.get("missing") or []) | {f for code, _ in checks for f in PROBLEM_FIELDS[code]}
    asked = [f for f in REQUIRED_FIELDS if f in wanted]
    if asked:
        fields = ", ".join(t(f"field_{f}", language) for f in asked)
        parts.append(t("ask_missing", language, fields=fields))
    answer = interrupt({"type": "question", "message": "\n".join(parts), "language": language, "asked": asked})
    return {"user_input": str(answer), "asked": asked}


# ---------------------------------------------------------------- search (parallel)
def search_flights(state: TripState) -> dict:
    return {"flights": flight_provider.search_round_trip(state["prefs"], TRAVEL_PROVIDER)}


def search_hotels(state: TripState) -> dict:
    hotels, note = hotel_provider.search_hotels(state["prefs"], TRAVEL_PROVIDER)
    return {"hotels": hotels, "hotel_note": note}


def search_activities(state: TripState) -> dict:
    return {"activities": activity_provider.search_activities(state["prefs"], TRAVEL_PROVIDER)}


# ---------------------------------------------------------------- select + plan
def select(state: TripState) -> dict:
    """Budget ke hisaab se flight + hotel chuno (plain Python, LLM nahi)."""
    language = lang(state)
    try:
        selection = budget.select_options(state["prefs"], state["flights"], state["hotels"])
    except ValueError as e:
        return {"status": "error", "final_message": f"❌ {t(str(e), language)}"}
    # User ko uski bhasha mein saaf batao ki data asli hai ya sample
    notes = []
    if state["flights"].get("note"):
        notes.append(t("flight_fallback", language, reason=state["flights"]["note"]))
    if state.get("hotel_note"):
        notes.append(t("hotel_fallback", language, reason=state["hotel_note"]))
    selection["data_notes"] = notes
    selection["live_data"] = TRAVEL_PROVIDER == "serpapi" and not notes
    via = state["flights"].get("via")
    selection["route_notes"] = [t("nearby_airport", language,
                                  old=f"{via['from']} → {via['to']}",
                                  new=f"{via['new_from']} → {via['new_to']}")] if via else []
    selection["warning_texts"] = budget.warning_texts(selection, language)
    # Budget se upar ho to bachat ke tareeke (plain Python hisaab, LLM nahi)
    selection["savings"] = savings.savings_options(state["prefs"], selection, state["hotels"])
    return {"selection": selection, "status": "selected"}


def route_after_select(state: TripState) -> str:
    return "end" if state.get("status") == "error" else "planner"


PLANNER_SYSTEM = """You are an expert Indian travel planner. Write the whole answer in {language}.
Rules:
- Use exactly the flights, hotel and prices given. Do not change them or invent new prices.
- Start day 1 after the outbound flight lands. On the last day, leave for the airport at least
  2.5 hours before the return flight.
- For each day: morning / afternoon / evening, food suggestions (respect the food preference),
  and an estimated cost for that day (₹).
- Put places matching the user's interests first. Fill each day according to the pace
  (relaxed = 2 things, moderate = 3, packed = 4-5).
- If the user asked for changes, follow them.
- Begin with 2-3 short bullet points (no heading) explaining how this plan fits the user's
  preferences: food, pace, hotel type and interests. Mention only preferences that are set.
- Use Markdown. Every day must have a heading exactly like '### Day 1 (15 Jan)', in every language.
- End with a '### Tips' section with 3-4 short practical tips (packing, local transport, booking)."""


def as_text(content) -> str:
    """LLM ka jawab text mein. Naye Gemini models jawab ko blocks ki list mein bhejte hain:
    [{'type': 'text', 'text': '...'}, ...]. Unmein se sirf text wale hisse jodo."""
    if isinstance(content, str):
        return content
    parts = []
    for block in content or []:
        if isinstance(block, str):
            parts.append(block)
        elif isinstance(block, dict) and block.get("type") == "text":
            parts.append(block.get("text", ""))
    return "".join(parts)


def planner(state: TripState) -> dict:
    sel = state["selection"]
    feedback = state.get("feedback") or []
    language = LANGUAGE_FOR_LLM.get(lang(state), LANGUAGE_FOR_LLM["english"])
    # LLM ko sirf kaam ki baatein (photo ke lambe links nahi), taaki prompt chhota rahe
    places = [{k: p[k] for k in ("name", "description", "rating", "price", "match") if p.get(k)}
              for p in state.get("activities") or []]
    human = (
        f"Preferences: {state['prefs']}\n\n"
        f"Chosen outbound flight: {sel['outbound']}\n"
        f"Chosen return flight: {sel['return']}\n"
        f"Hotel: {sel['hotel']}\n"
        f"Budget breakdown: {sel['costs']}\n"
        f"Route note (plan the train/road part if present): {sel.get('route_notes') or 'none'}\n\n"
        f"Famous places at the destination (match=True means it matches the user's interests). "
        f"Build the days around these real places: "
        f"{places or 'No list available, suggest popular places yourself.'}\n\n"
        f"Changes requested by the user: {feedback if feedback else 'none'}"
    )
    response = get_llm().invoke([SystemMessage(PLANNER_SYSTEM.format(language=language)), HumanMessage(human)])
    return {"itinerary": as_text(response.content), "status": "planned"}


# ---------------------------------------------------------------- review (human in the loop)
APPROVE_WORDS = {"approve", "approved", "yes", "haan", "ha", "ok", "okay", "book", "confirm", "done", "हाँ"}
CANCEL_WORDS = {"cancel", "no", "nahi", "stop", "exit", "नहीं"}


def parse_review(value) -> dict:
    """UI dict bhejta hai; CLI plain text. Dono ko ek format mein lao.
    UI ke dict mein "prefs" bhi ho sakta hai (sidebar form se badli hui preferences)."""
    if isinstance(value, dict):
        return {"action": value.get("action", "change"), "text": value.get("text", ""),
                "prefs": value.get("prefs") or {}}
    text = str(value).strip()
    if text.lower() in APPROVE_WORDS:
        return {"action": "approve", "text": ""}
    if text.lower() in CANCEL_WORDS:
        return {"action": "cancel", "text": ""}
    return {"action": "change", "text": text}


def review(state: TripState) -> Command[Literal["book", "cancelled", "intake"]]:
    """Booking se pehle user ka approval. Bina approve ke kabhi booking nahi hogi."""
    language = lang(state)
    decision = parse_review(interrupt({
        "type": "review",
        "summary": budget.format_summary(state["selection"], language),   # CLI ke liye text
        "selection": state["selection"],                                    # UI cards ke liye data
        "prefs": state["prefs"],                                            # UI mein preference chips
        "places": state.get("activities") or [],                            # UI mein famous places cards
        "itinerary": state["itinerary"],
        "message": t("review_prompt", language),
        "language": language,
    }))
    if decision["action"] == "approve":
        return Command(goto="book")
    if decision["action"] == "cancel":
        return Command(goto="cancelled")
    return replan(state, decision)


def replan(state: TripState, decision: dict) -> Command:
    """Change: intake se dobara shuru (dobara search + plan).
    Text change (jaise 'budget 80000 kar do') LLM samjhega; form ki prefs seedhe lag jaati hain."""
    update = {"user_input": decision.get("text", "")}
    if decision.get("text"):
        update["feedback"] = [decision["text"]]
    if decision.get("prefs"):
        update["prefs"] = {**(state.get("prefs") or {}), **decision["prefs"]}
    return Command(goto="intake", update=update)


# ---------------------------------------------------------------- book / cancel
def book(state: TripState) -> dict:
    language = lang(state)
    sel = state["selection"]
    try:
        flight = flight_provider.book_flights([sel["outbound"], sel["return"]], sel["travelers"], TRAVEL_PROVIDER)
        hotel = hotel_provider.book_hotel(sel["hotel"], sel["nights"], sel["rooms"], TRAVEL_PROVIDER)
    except Exception as e:  # real API mein network/price-change errors aa sakte hain
        return {"status": "error", "final_message": t("booking_failed", language, error=e)}

    message = (
        f"## {t('booked_title', language)}\n\n"
        f"- ✈️ Flight PNR: **{flight['pnr']}**\n"
        f"- 🏨 Hotel confirmation: **{hotel['confirmation']}** ({sel['hotel']['name']})\n"
        f"- 💰 Estimated total: ₹{sel['costs']['total']:,}\n\n"
        f"_{t('simulated_note', language)}_\n\n---\n\n{state['itinerary']}"
    )
    return {"bookings": {"flight": flight, "hotel": hotel}, "status": "booked", "final_message": message}


NEW_WORDS = {"new", "naya", "naya trip", "new trip", "end", "exit", "bas"}
BACK_WORDS = {"back", "wapas", "plan", "pichhla plan", "show plan", "previous plan"}


def parse_after_cancel(value) -> dict:
    """Cancel ke baad user ne kya chuna: new (naya trip), back (pichhla plan), change (kuch badlo)."""
    if isinstance(value, dict):
        return {"action": value.get("action", "change"), "text": value.get("text", ""),
                "prefs": value.get("prefs") or {}}
    text = str(value).strip()
    if text.lower() in NEW_WORDS:
        return {"action": "new", "text": ""}
    if text.lower() in BACK_WORDS:
        return {"action": "back", "text": ""}
    return {"action": "change", "text": text}


def cancelled(state: TripState) -> Command[Literal["intake", "review", "__end__"]]:
    """Cancel par booking nahi hoti. User se poochho: naya trip, pichhla plan, ya isi trip mein change."""
    language = lang(state)
    decision = parse_after_cancel(interrupt({
        "type": "cancelled",
        "message": t("cancel_prompt", language),
        "language": language,
    }))
    if decision["action"] == "back":
        return Command(goto="review")
    if decision["action"] == "change" and (decision["text"] or decision.get("prefs")):
        return replan(state, decision)
    return Command(goto=END, update={"status": "cancelled", "final_message": t("cancelled_final", language)})