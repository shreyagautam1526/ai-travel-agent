"""Graph ke saare nodes. Har node ek function hai jo state leta hai aur
state ka sirf woh hissa return karta hai jo badalna hai."""
from datetime import date
from typing import Literal

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.types import Command, interrupt

from . import budget
from .config import TRAVEL_PROVIDER, get_llm
from .providers import activities as activity_provider
from .providers import flights as flight_provider
from .providers import hotels as hotel_provider
from .state import FIELD_LABELS, REQUIRED_FIELDS, TripPrefs, TripState

MAX_TRIP_NIGHTS = 30


# ---------------------------------------------------------------- intake
def _validate(prefs: dict) -> list[str]:
    """Dates aur budget check karo. Galti mile to user ko samajh aane wala message do."""
    problems = []
    try:
        start = date.fromisoformat(prefs["start_date"]) if prefs.get("start_date") else None
        end = date.fromisoformat(prefs["end_date"]) if prefs.get("end_date") else None
    except ValueError:
        return ["Dates samajh nahi aayi. Please YYYY-MM-DD ya '15 Jan' jaisa format use karein."]
    if start and start < date.today():
        problems.append(f"Jaane ki date ({start}) beet chuki hai.")
    if start and end and end <= start:
        problems.append("Wapsi ki date jaane ki date ke baad honi chahiye.")
    if start and end and (end - start).days > MAX_TRIP_NIGHTS:
        problems.append(f"Abhi {MAX_TRIP_NIGHTS} raat tak ke trips hi plan ho sakte hain.")
    if prefs.get("budget_inr") is not None and prefs["budget_inr"] <= 0:
        problems.append("Budget 0 se zyada hona chahiye.")
    if prefs.get("origin") and prefs.get("destination") and (
        prefs["origin"].strip().lower() == prefs["destination"].strip().lower()
    ):
        problems.append("Kahan se aur kahan jaana hai, dono same hain.")
    return problems


def intake(state: TripState) -> dict:
    """User ke message se preferences nikalo aur purani preferences ke saath merge karo."""
    current = state.get("prefs") or {}
    extractor = get_llm().with_structured_output(TripPrefs)
    extracted: TripPrefs = extractor.invoke([
        SystemMessage(
            "You extract travel preferences from the user's message (Hindi, Hinglish or English). "
            f"Today is {date.today().isoformat()}; resolve relative dates like 'next Friday' "
            "or '15 Jan' to YYYY-MM-DD in the future. Start from the CURRENT preferences and "
            "apply only what the new message changes. Return the complete updated preferences. "
            "Never invent values the user did not give; leave them null."
        ),
        HumanMessage(f"CURRENT preferences: {current}\n\nNEW message: {state['user_input']}"),
    ])
    new = extracted.model_dump()
    # Safety net: LLM ne koi purani value null kar di ho to purani rakho
    prefs = {**current, **{k: v for k, v in new.items() if v not in (None, "")}}
    prefs["travelers"] = prefs.get("travelers") or 1

    missing = [f for f in REQUIRED_FIELDS if not prefs.get(f)]
    return {"prefs": prefs, "missing": missing, "problems": _validate(prefs), "status": "intake"}


def route_after_intake(state: TripState):
    if state.get("missing") or state.get("problems"):
        return "ask_user"
    # List return karne par teeno search nodes parallel chalte hain
    return ["search_flights", "search_hotels", "search_activities"]


def ask_user(state: TripState) -> dict:
    """Missing info ke liye graph yahan rukta hai. Is node mein sirf interrupt hai,
    kyunki resume par node shuru se dobara chalta hai (LLM call dobara nahi honi chahiye)."""
    parts = list(state.get("problems") or [])
    if state.get("missing"):
        parts.append("Mujhe yeh bhi bataiye: " + ", ".join(FIELD_LABELS[f] for f in state["missing"]) + ".")
    answer = interrupt({"type": "question", "message": "\n".join(parts)})
    return {"user_input": str(answer)}


# ---------------------------------------------------------------- search (parallel)
def search_flights(state: TripState) -> dict:
    return {"flights": flight_provider.search_round_trip(state["prefs"], TRAVEL_PROVIDER)}


def search_hotels(state: TripState) -> dict:
    return {"hotels": hotel_provider.search_hotels(state["prefs"], TRAVEL_PROVIDER)}


def search_activities(state: TripState) -> dict:
    return {"activities": activity_provider.search_activities(state["prefs"])}


# ---------------------------------------------------------------- select + plan
def select(state: TripState) -> dict:
    """Budget ke hisaab se flight + hotel chuno (plain Python, LLM nahi)."""
    try:
        selection = budget.select_options(state["prefs"], state["flights"], state["hotels"])
    except ValueError as e:
        return {"status": "error", "final_message": f"❌ {e}"}
    return {"selection": selection, "status": "selected"}


def route_after_select(state: TripState) -> str:
    return "end" if state.get("status") == "error" else "planner"


PLANNER_SYSTEM = """Tum ek expert Indian travel planner ho. Simple Hinglish mein likho.
Rules:
- Flights, hotel aur prices jo diye gaye hain wahi use karo. Inhe badlo mat, naye prices mat banao.
- Pehle din ka plan flight arrive hone ke baad se shuru karo, aur aakhri din flight se kam se kam
  2.5 ghante pehle airport ke liye nikalna rakho.
- Har din: Subah / Dopahar / Shaam, khaane ke suggestions (food preference ka dhyan rakho),
  aur us din ka andaza kharcha (₹).
- User ki interests wali jagahon ko pehle rakho. Pace ke hisaab se din bharo
  (relaxed = 2 cheezein, moderate = 3, packed = 4-5).
- Agar user ne changes maange hain to unhe zaroor follow karo.
- Markdown use karo: har din ke liye '### Day N (date)' heading.
- Aakhir mein 3-4 chhote practical tips do (packing, local transport, booking)."""


def planner(state: TripState) -> dict:
    sel = state["selection"]
    feedback = state.get("feedback") or []
    human = (
        f"Preferences: {state['prefs']}\n\n"
        f"Chuni hui outbound flight: {sel['outbound']}\n"
        f"Chuni hui return flight: {sel['return']}\n"
        f"Hotel: {sel['hotel']}\n"
        f"Budget breakdown: {sel['costs']}\n\n"
        f"Suggested activities (match=True wale user ki interests se milte hain): "
        f"{state.get('activities') or 'Koi list nahi hai, popular jagahein khud suggest karo.'}\n\n"
        f"User ke maange hue changes: {feedback if feedback else 'koi nahi'}"
    )
    response = get_llm().invoke([SystemMessage(PLANNER_SYSTEM), HumanMessage(human)])
    return {"itinerary": response.content, "status": "planned"}


# ---------------------------------------------------------------- review (human in the loop)
APPROVE_WORDS = {"approve", "approved", "yes", "haan", "ha", "ok", "okay", "book", "confirm", "done"}
CANCEL_WORDS = {"cancel", "no", "nahi", "stop", "exit"}


def parse_review(value) -> dict:
    """UI dict bhejta hai; CLI plain text. Dono ko ek format mein lao."""
    if isinstance(value, dict):
        return {"action": value.get("action", "change"), "text": value.get("text", "")}
    text = str(value).strip()
    if text.lower() in APPROVE_WORDS:
        return {"action": "approve", "text": ""}
    if text.lower() in CANCEL_WORDS:
        return {"action": "cancel", "text": ""}
    return {"action": "change", "text": text}


def review(state: TripState) -> Command[Literal["book", "cancelled", "intake"]]:
    """Booking se pehle user ka approval. Bina approve ke kabhi booking nahi hogi."""
    decision = parse_review(interrupt({
        "type": "review",
        "summary": budget.format_summary(state["selection"]),
        "itinerary": state["itinerary"],
        "message": "Plan theek hai? 'approve' likho booking ke liye, 'cancel' likho rokne ke liye, "
                   "ya batao kya badalna hai.",
    }))
    if decision["action"] == "approve":
        return Command(goto="book")
    if decision["action"] == "cancel":
        return Command(goto="cancelled")
    # Change: intake se dobara shuru karo, taaki budget/hotel type jaise changes prefs mein jaayein
    return Command(goto="intake", update={"user_input": decision["text"], "feedback": [decision["text"]]})


# ---------------------------------------------------------------- book / cancel
def book(state: TripState) -> dict:
    sel = state["selection"]
    try:
        flight = flight_provider.book_flights([sel["outbound"], sel["return"]], sel["travelers"], TRAVEL_PROVIDER)
        hotel = hotel_provider.book_hotel(sel["hotel"], sel["nights"], sel["rooms"], TRAVEL_PROVIDER)
    except Exception as e:  # real API mein network/price-change errors aa sakte hain
        return {"status": "error", "final_message": f"❌ Booking nahi ho payi: {e}"}

    mock_note = "\n\n_Note: Yeh mock booking hai, asli ticket nahi bana hai._" if flight.get("mock") else ""
    message = (
        "## 🎉 Booking confirmed!\n\n"
        f"- ✈️ Flight PNR: **{flight['pnr']}**\n"
        f"- 🏨 Hotel confirmation: **{hotel['confirmation']}** ({sel['hotel']['name']})\n"
        f"- 💰 Estimated total: ₹{sel['costs']['total']:,}"
        f"{mock_note}\n\n---\n\n{state['itinerary']}"
    )
    return {"bookings": {"flight": flight, "hotel": hotel}, "status": "booked", "final_message": message}


def cancelled(state: TripState) -> dict:
    return {"status": "cancelled", "final_message": "Theek hai, koi booking nahi ki gayi. Naya trip plan karna ho to batana! 👋"}