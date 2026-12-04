"""Tests bina API key ke chalte hain: asli LLM ki jagah FakeLLM use hota hai.
Chalane ke liye:  pytest -v"""
import uuid
from datetime import date, timedelta

import pytest
from langchain_core.messages import AIMessage

from travel_agent import budget, nodes
from travel_agent.providers import activities, flights, hotels, serpapi_client
from travel_agent.providers.serpapi_client import SerpApiError

REAL_SERPAPI_SEARCH = serpapi_client.search   # tests block karne se pehle asli function save

START = (date.today() + timedelta(days=30)).isoformat()
END = (date.today() + timedelta(days=34)).isoformat()


# ---------------------------------------------------------------- Fake LLM
# User ke message ke kisi hisse se -> LLM kya "extract" karega
SCRIPT = {
    "delhi se goa": {"origin": "Delhi", "destination": "Goa", "travelers": 2,
                     "interests": ["beaches", "food"]},
    "dates": {"start_date": START, "end_date": END, "budget_inr": 80000},
    "premium": {"hotel_type": "premium"},
    "jaana hai": {"language": "hinglish"},      # Hinglish user
    "i want to go": {"language": "english"},    # English user
    "मुझे": {"language": "hindi"},              # Hindi (Devanagari) user
    # screenshot wala case: dono shehar same
    "agra to agra": {"origin": "Agra", "destination": "Agra", "start_date": START, "end_date": END,
                     "budget_inr": 30000, "language": "english"},
    "agra to delhi": {"origin": "Agra", "destination": "Delhi"},
    "delhi trip with": {"destination": "Delhi", "travelers": 2, "budget_inr": 10000, "language": "english"},
    "agra se himachal": {"origin": "Agra", "destination": "Himachal", "travelers": 2, "start_date": START,
                         "end_date": END, "budget_inr": 20000},
}


class _Structured:
    last_system = ""             # intake ko kya instruction mila (aakhri sawaal ka context check karne ke liye)

    def __init__(self, schema):
        self.schema = schema

    def invoke(self, messages):
        _Structured.last_system = messages[0].content
        new_message = messages[-1].content.split("NEW message:")[-1].lower()
        values = {}
        for key, extracted in SCRIPT.items():
            if key in new_message:
                values.update(extracted)
        return self.schema(**values)


class FakeLLM:
    last_system_prompt = ""      # planner ko kya instruction mila, tests check karte hain

    def with_structured_output(self, schema):
        return _Structured(schema)

    last_human_prompt = ""

    def invoke(self, messages):
        FakeLLM.last_system_prompt = messages[0].content
        FakeLLM.last_human_prompt = messages[-1].content
        return AIMessage(content="### Day 1\nBeach pe aaram.\n### Day 2\nFort Aguada.")


@pytest.fixture(autouse=True)
def no_real_serpapi(monkeypatch):
    """Har test mein: sample data, aur galti se bhi asli SerpApi call na ho (free searches bachao)."""
    monkeypatch.setattr(nodes, "TRAVEL_PROVIDER", "mock")

    def blocked(params):
        raise AssertionError("Tests mein asli SerpApi call nahi honi chahiye")
    monkeypatch.setattr(serpapi_client, "search", blocked)
    monkeypatch.setattr(flights, "search", blocked)
    monkeypatch.setattr(hotels, "search", blocked)
    monkeypatch.setattr(activities, "search", blocked)


@pytest.fixture
def fake_llm(monkeypatch):
    monkeypatch.setattr(nodes, "get_llm", lambda: FakeLLM())


# ---------------------------------------------------------------- budget
def _prefs(**kw):
    p = {"origin": "Delhi", "destination": "Goa", "start_date": START, "end_date": END,
         "travelers": 2, "budget_inr": 80000}
    p.update(kw)
    return p


def test_budget_picks_hotel_within_budget():
    p = _prefs()
    sel = budget.select_options(p, flights.search_round_trip(p), hotels.search_hotels(p)[0])
    assert sel["nights"] == 4 and sel["rooms"] == 1
    assert sel["costs"]["total"] <= p["budget_inr"]
    assert sel["warnings"] == []


def test_budget_warns_when_too_low():
    p = _prefs(budget_inr=5000)
    sel = budget.select_options(p, flights.search_round_trip(p), hotels.search_hotels(p)[0])
    assert sel["warnings"]
    assert sel["costs"]["total"] > 5000


def test_hotel_type_is_respected():
    p = _prefs(hotel_type="premium", budget_inr=200000)
    sel = budget.select_options(p, flights.search_round_trip(p), hotels.search_hotels(p)[0])
    assert sel["hotel"]["tier"] == "premium"


# ---------------------------------------------------------------- validation + review parsing
def test_validate_catches_bad_dates():
    past = (date.today() - timedelta(days=3)).isoformat()
    assert nodes._validate(_prefs(start_date=past))
    assert nodes._validate(_prefs(end_date=START))           # end == start
    assert nodes._validate(_prefs(start_date="15th Jan"))    # galat format
    assert nodes._validate(_prefs()) == []


@pytest.mark.parametrize("value, action", [
    ("haan", "approve"), ("Approve", "approve"), ("cancel", "cancel"),
    ("hotel premium kar do", "change"), ({"action": "approve"}, "approve"),
])
def test_parse_review(value, action):
    assert nodes.parse_review(value)["action"] == action


def test_intake_keeps_old_prefs(fake_llm):
    out = nodes.intake({"user_input": "dates aur budget",
                        "prefs": {"origin": "Delhi", "destination": "Goa", "interests": ["beaches"]}})
    assert out["prefs"]["origin"] == "Delhi"
    assert out["prefs"]["interests"] == ["beaches"]          # bug fix: khaali list purane interests na mitaaye
    assert out["prefs"]["budget_inr"] == 80000
    assert out["missing"] == []


# ---------------------------------------------------------------- poora graph (end to end)
def test_full_flow_with_change_then_approve(fake_llm):
    from travel_agent.graph import build_graph
    from travel_agent.runner import resume_trip, start_trip

    app, tid = build_graph(), str(uuid.uuid4())

    r = start_trip(app, tid, "Delhi se Goa jaana hai, 2 log, beaches pasand hain")
    assert r["kind"] == "interrupt" and r["payload"]["type"] == "question"
    assert "budget" in r["payload"]["message"]

    r = resume_trip(app, tid, "dates 30 din baad se 4 raat, budget 80000")
    assert r["payload"]["type"] == "review"
    assert "Day 1" in r["payload"]["itinerary"]

    r = resume_trip(app, tid, "hotel premium kar do")          # change maanga
    assert r["payload"]["type"] == "review"
    state = app.get_state({"configurable": {"thread_id": tid}}).values
    assert state["selection"]["hotel"]["tier"] == "premium"
    assert state["feedback"] == ["hotel premium kar do"]

    r = resume_trip(app, tid, "approve")
    assert r["kind"] == "done"
    assert r["state"]["status"] == "booked"
    assert "PNR" in r["message"]


def test_cancel_does_not_book(fake_llm):
    from travel_agent.graph import build_graph
    from travel_agent.runner import resume_trip, start_trip

    app, tid = build_graph(), str(uuid.uuid4())
    start_trip(app, tid, "Delhi se Goa")
    resume_trip(app, tid, "dates aur budget")
    r = resume_trip(app, tid, {"action": "cancel"})
    assert r["payload"]["type"] == "cancelled"               # ab user se poochha jata hai
    r = resume_trip(app, tid, {"action": "new"})
    assert r["kind"] == "done"
    assert r["state"]["status"] == "cancelled"
    assert not r["state"].get("bookings")


def test_after_cancel_back_shows_same_plan(fake_llm):
    from travel_agent.graph import build_graph
    from travel_agent.runner import resume_trip, start_trip

    app, tid = build_graph(), str(uuid.uuid4())
    start_trip(app, tid, "Delhi se Goa")
    first = resume_trip(app, tid, "dates aur budget")
    resume_trip(app, tid, {"action": "cancel"})
    r = resume_trip(app, tid, {"action": "back"})
    assert r["payload"]["type"] == "review"
    assert r["payload"]["selection"] == first["payload"]["selection"]   # wahi plan, dobara search nahi


def test_after_cancel_change_replans(fake_llm):
    from travel_agent.graph import build_graph
    from travel_agent.runner import resume_trip, start_trip

    app, tid = build_graph(), str(uuid.uuid4())
    start_trip(app, tid, "Delhi se Goa")
    resume_trip(app, tid, "dates aur budget")
    resume_trip(app, tid, {"action": "cancel"})
    r = resume_trip(app, tid, {"action": "change", "text": "hotel premium kar do"})
    assert r["payload"]["type"] == "review"
    assert r["payload"]["selection"]["hotel"]["tier"] == "premium"
    r = resume_trip(app, tid, "approve")
    assert r["state"]["status"] == "booked"


@pytest.mark.parametrize("value, action", [
    ("naya trip", "new"), ("wapas", "back"), ("budget 90000 kar do", "change"), ({"action": "back"}, "back"),
])
def test_parse_after_cancel(value, action):
    assert nodes.parse_after_cancel(value)["action"] == action


# ---------------------------------------------------------------- Stage 2: asli data (SerpApi) - fake responses
FAKE_FLIGHTS = {
    "best_flights": [{
        "flights": [{"departure_airport": {"id": "DEL", "time": "2027-01-15 06:00"},
                     "arrival_airport": {"id": "GOI", "time": "2027-01-15 08:35"},
                     "duration": 155, "airline": "IndiGo", "flight_number": "6E 2041"}],
        "total_duration": 155, "price": 5480,
    }],
    "other_flights": [
        {"flights": [{"departure_airport": {"id": "DEL", "time": "2027-01-15 09:00"},
                      "arrival_airport": {"id": "BOM", "time": "2027-01-15 11:10"},
                      "airline": "Air India", "flight_number": "AI 805"},
                     {"departure_airport": {"id": "BOM", "time": "2027-01-15 13:00"},
                      "arrival_airport": {"id": "GOI", "time": "2027-01-15 14:15"},
                      "airline": "Air India", "flight_number": "AI 663"}],
         "layovers": [{"duration": 110, "id": "BOM"}], "total_duration": 315, "price": 4300},
        {"flights": [{"departure_airport": {"id": "DEL", "time": "2027-01-15 20:00"},
                      "arrival_airport": {"id": "GOI", "time": "2027-01-15 22:30"},
                      "airline": "Akasa Air", "flight_number": "QP 1331"}]},   # price nahi -> skip
    ],
}
FAKE_SIGHTS = {"top_sights": {"sights": [
    {"title": "Fort Aguada", "description": "17th-century Portuguese fort with a lighthouse",
     "rating": 4.4, "reviews": 52000, "thumbnail": "https://example.com/fort.jpg", "link": "https://example.com/f"},
    {"title": "Baga Beach", "description": "Lively beach with water sports and shacks",
     "rating": 4.3, "reviews": 61000, "price": "Free"},
    {"description": "naam nahi -> skip"},
]}}
FAKE_HOTELS = {"properties": [
    {"name": "Sea Breeze Resort", "type": "hotel", "extracted_hotel_class": 4, "hotel_class": "4-star hotel",
     "overall_rating": 4.4, "rate_per_night": {"extracted_lowest": 7200}, "link": "https://example.com"},
    {"name": "Cosy Homestay", "type": "vacation rental", "overall_rating": 4.6,
     "rate_per_night": {"extracted_lowest": 2100}},
    {"name": "No Price Hotel", "rate_per_night": {}},                                   # skip
]}


def test_parse_google_flights():
    offers = flights._parse_google_flights(FAKE_FLIGHTS)
    assert len(offers) == 2                                  # bina price wali flight skip
    cheapest = offers[0]
    assert cheapest["price_per_person"] == 4300 and cheapest["stops"] == 1
    assert cheapest["from"] == "DEL" and cheapest["to"] == "GOI"
    assert cheapest["airline"] == "Air India"                # same airline do baar nahi


def test_parse_google_hotels_tiers():
    found = {h["name"]: h for h in hotels._parse_google_hotels(FAKE_HOTELS)}
    assert set(found) == {"Sea Breeze Resort", "Cosy Homestay"}
    assert found["Sea Breeze Resort"]["tier"] == "premium"   # 4 star
    assert found["Cosy Homestay"]["tier"] == "budget"        # star nahi -> price se


def test_live_search_uses_serpapi(monkeypatch):
    calls = []
    monkeypatch.setattr(flights, "search", lambda params: calls.append(params) or FAKE_FLIGHTS)
    monkeypatch.setattr(hotels, "search", lambda params: calls.append(params) or FAKE_HOTELS)
    p = _prefs(origin_airport="DEL", destination_airport="GOI")
    f = flights.search_round_trip(p, "serpapi")
    h, note = hotels.search_hotels(p, "serpapi")
    assert f["source"] == "live" and f["note"] == "" and note == ""
    assert [c["adults"] for c in calls if c["engine"] == "google_flights"] == ["1", "1"]   # per person price
    assert calls[0]["arrival_id"] == "GOI,GOX"                                             # Goa ke dono airports
    assert calls[1]["departure_id"] == "GOI,GOX" and calls[1]["arrival_id"] == "DEL"       # wapsi
    assert {x["name"] for x in h} == {"Sea Breeze Resort", "Cosy Homestay"}


def test_falls_back_to_sample_data_when_serpapi_fails(monkeypatch):
    def fail(params):
        raise SerpApiError("Your account has run out of searches.")
    monkeypatch.setattr(flights, "search", fail)
    monkeypatch.setattr(hotels, "search", fail)
    f = flights.search_round_trip(_prefs(), "serpapi")
    h, note = hotels.search_hotels(_prefs(), "serpapi")
    assert f["source"] == "sample" and "run out of searches" in f["note"]
    assert h and "run out of searches" in note


def test_missing_key_gives_clear_error(monkeypatch):
    monkeypatch.setattr(serpapi_client, "SERPAPI_API_KEY", "")
    with pytest.raises(SerpApiError, match="SERPAPI_API_KEY"):
        REAL_SERPAPI_SEARCH({"engine": "google_flights"})   # key nahi to network call hi nahi hoti


def test_full_flow_with_live_data(fake_llm, monkeypatch):
    from travel_agent.graph import build_graph
    from travel_agent.runner import resume_trip, start_trip

    monkeypatch.setattr(nodes, "TRAVEL_PROVIDER", "serpapi")
    monkeypatch.setattr(flights, "search", lambda params: FAKE_FLIGHTS)
    monkeypatch.setattr(hotels, "search", lambda params: FAKE_HOTELS)
    monkeypatch.setattr(activities, "search", lambda params: FAKE_SIGHTS)

    app, tid = build_graph(), str(uuid.uuid4())
    start_trip(app, tid, "Delhi se Goa")
    r = resume_trip(app, tid, "dates aur budget")
    assert r["payload"]["type"] == "review"
    assert "live" in r["payload"]["summary"]
    assert [x["name"] for x in r["payload"]["places"]][:2] == ["Baga Beach", "Fort Aguada"]  # beaches pehle
    assert "Fort Aguada" in FakeLLM.last_human_prompt and "example.com/fort.jpg" not in FakeLLM.last_human_prompt
    r = resume_trip(app, tid, "approve")
    assert r["state"]["status"] == "booked"
    assert "simulated" in r["message"]


# ---------------------------------------------------------------- bug fixes
def test_airport_codes():
    from travel_agent.providers import to_code
    assert to_code("Goa") == "GOI,GOX"               # "GOA" nahi (woh Genoa, Italy hai)
    assert to_code("Goa", "GOA") == "GOI,GOX"        # LLM galat code de tab bhi list jeetti hai
    assert to_code("Shimla", "slv") == "SLV"         # list mein hai -> SLV
    assert to_code("BOM") == "BOM"


def test_as_text_handles_gemini_blocks():
    blocks = [{"type": "text", "text": "### Day 1\nBeach", "extras": {"signature": "abc"}},
              {"type": "text", "text": "\n### Day 2\nFort"}]
    assert nodes.as_text(blocks) == "### Day 1\nBeach\n### Day 2\nFort"
    assert nodes.as_text("plain text") == "plain text"


def test_prefers_reviewed_hotels_over_rentals():
    p = _prefs(budget_inr=100000)
    fl = flights.search_round_trip(p)
    rental = {"hotel_id": "r", "name": "1 RK rental", "tier": "budget", "price_per_night": 2000,
              "rating": 5.0, "kind": "vacation rental", "reviews": 3}
    new_hotel = {"hotel_id": "n", "name": "New Hotel", "tier": "mid", "price_per_night": 4000,
                 "rating": 4.9, "kind": "hotel", "reviews": 4}
    good_hotel = {"hotel_id": "g", "name": "Good Hotel", "tier": "mid", "price_per_night": 4500,
                  "rating": 4.3, "kind": "hotel", "reviews": 900}
    sel = budget.select_options(p, fl, [rental, new_hotel, good_hotel])
    assert sel["hotel"]["name"] == "Good Hotel"
    # User ne khud budget maanga ho to rental bhi chal sakta hai
    sel = budget.select_options(_prefs(hotel_type="budget"), fl, [rental, good_hotel])
    assert sel["hotel"]["name"] == "1 RK rental"


def test_review_payload_has_data_for_ui(fake_llm):
    from travel_agent.graph import build_graph
    from travel_agent.runner import resume_trip, start_trip

    app, tid = build_graph(), str(uuid.uuid4())
    start_trip(app, tid, "Delhi se Goa")
    r = resume_trip(app, tid, "dates aur budget")
    sel = r["payload"]["selection"]
    assert {"outbound", "return", "hotel", "costs"} <= set(sel)


# ---------------------------------------------------------------- bhasha: user jis bhasha mein likhe, usi mein jawab
def test_english_user_gets_english(fake_llm):
    from travel_agent.graph import build_graph
    from travel_agent.runner import resume_trip, start_trip

    app, tid = build_graph(), str(uuid.uuid4())
    r = start_trip(app, tid, "Delhi se Goa, I want to go with my friend")
    assert r["payload"]["language"] == "english"
    assert "Please tell me" in r["payload"]["message"]
    r = resume_trip(app, tid, "dates aur budget")                 # sirf dates/budget: bhasha wahi rahe
    assert r["payload"]["language"] == "english"
    assert "Does this plan look good?" in r["payload"]["message"]
    assert "simple English" in FakeLLM.last_system_prompt
    r = resume_trip(app, tid, {"action": "cancel"})
    assert "nothing has been booked" in r["payload"]["message"]


def test_hinglish_user_gets_hinglish(fake_llm):
    from travel_agent.graph import build_graph
    from travel_agent.runner import resume_trip, start_trip

    app, tid = build_graph(), str(uuid.uuid4())
    r = start_trip(app, tid, "Delhi se Goa jaana hai")
    assert r["payload"]["language"] == "hinglish"
    assert "Mujhe yeh bhi bataiye" in r["payload"]["message"]
    r = resume_trip(app, tid, "dates aur budget")
    assert "Plan theek hai?" in r["payload"]["message"]
    assert "Hinglish" in FakeLLM.last_system_prompt
    assert "Jaana" in r["payload"]["summary"]


def test_language_can_switch(fake_llm):
    from travel_agent.graph import build_graph
    from travel_agent.runner import resume_trip, start_trip

    app, tid = build_graph(), str(uuid.uuid4())
    start_trip(app, tid, "Delhi se Goa jaana hai")
    r = resume_trip(app, tid, "dates aur budget, I want to go in English please")
    assert r["payload"]["language"] == "english"
    assert "Does this plan look good?" in r["payload"]["message"]


def test_hindi_user_gets_hindi_itinerary(fake_llm):
    from travel_agent.graph import build_graph
    from travel_agent.runner import resume_trip, start_trip

    app, tid = build_graph(), str(uuid.uuid4())
    start_trip(app, tid, "Delhi se Goa मुझे जाना है")
    resume_trip(app, tid, "dates aur budget")
    assert "Devanagari" in FakeLLM.last_system_prompt


def test_budget_warning_in_user_language():
    p = _prefs(budget_inr=5000)
    sel = budget.select_options(p, flights.search_round_trip(p), hotels.search_hotels(p)[0])
    assert "more than your budget" in " ".join(budget.warning_texts(sel, "english"))
    assert "zyada hai" in " ".join(budget.warning_texts(sel, "hinglish"))


def test_every_message_exists_in_both_languages():
    from travel_agent.texts import TEXTS
    assert set(TEXTS["en"]) == set(TEXTS["hi"])


# ---------------------------------------------------------------- preference form
def test_form_preferences_used_from_the_start(fake_llm):
    from travel_agent.graph import build_graph
    from travel_agent.runner import resume_trip, start_trip

    app, tid = build_graph(), str(uuid.uuid4())
    form = {"food_pref": "veg", "pace": "relaxed", "hotel_type": "premium", "interests": ["beaches"]}
    start_trip(app, tid, "Delhi se Goa", prefs=form)
    r = resume_trip(app, tid, "dates aur budget")
    assert r["payload"]["prefs"]["food_pref"] == "veg"
    assert r["payload"]["selection"]["hotel"]["tier"] == "premium"
    assert "'food_pref': 'veg'" in FakeLLM.last_human_prompt              # planner ko pasand pata hai
    assert "fits the user's" in FakeLLM.last_system_prompt                 # aur use batana hai kyun chuna


def test_apply_form_preferences_to_current_plan(fake_llm):
    from travel_agent.graph import build_graph
    from travel_agent.runner import resume_trip, start_trip

    app, tid = build_graph(), str(uuid.uuid4())
    start_trip(app, tid, "Delhi se Goa jaana hai")
    first = resume_trip(app, tid, "dates aur budget")
    assert first["payload"]["selection"]["hotel"]["tier"] != "luxury"
    r = resume_trip(app, tid, {"action": "change", "text": "", "prefs": {"hotel_type": "luxury"}})
    assert r["payload"]["type"] == "review"
    assert r["payload"]["selection"]["hotel"]["tier"] == "luxury"
    assert r["payload"]["language"] == "hinglish"                          # bhasha nahi badli
    state = app.get_state({"configurable": {"thread_id": tid}}).values
    assert state.get("feedback", []) == []                                 # khaali change feedback nahi bana


# ---------------------------------------------------------------- Google Calendar
CAL_PREFS = {"destination": "Goa", "start_date": "2027-01-15", "end_date": "2027-01-19"}
CAL_ITINERARY = ("Your plan fits your veg food preference.\n\n"
                 "### Day 1 (15 Jan) - Arrival\n* **Subah:** beach, chill\n\n"
                 "### Day 2 (16 Jan)\n* Fort Aguada\n\n---\n\n"
                 "### Day 9 (wrong)\n* trip ke baad\n\n### Tips\n1. Scooty rent karo")


def _cal_selection():
    def f(a, b, dep, arr):
        return {"from": a, "to": b, "airline": "IndiGo", "flight_no": "6E 2041",
                "depart": dep, "arrive": arr, "price_per_person": 5480}
    return {"outbound": f("DEL", "GOI", "2027-01-15 06:00", "2027-01-15 08:35"),
            "return": f("GOI", "DEL", "2027-01-19 19:55", "2027-01-19 22:30"),
            "hotel": {"name": "Sea Breeze, Calangute; Goa", "price_per_night": 7200, "link": "https://example.com"},
            "nights": 4}


def test_calendar_events():
    from travel_agent.calendar_export import trip_events
    events = trip_events(CAL_PREFS, _cal_selection(), CAL_ITINERARY)
    assert [e["id"] for e in events] == ["flight-out", "hotel", "day-1", "day-2", "flight-return"]
    day2 = events[3]
    assert str(day2["start"]) == "2027-01-16" and "Fort Aguada" in day2["details"]
    assert "**" not in events[2]["details"]                                # markdown saaf


def test_google_calendar_link():
    from urllib.parse import parse_qs, urlparse
    from travel_agent.calendar_export import google_calendar_link, trip_events
    events = trip_events(CAL_PREFS, _cal_selection(), CAL_ITINERARY)
    flight = parse_qs(urlparse(google_calendar_link(events[0])).query)
    assert flight["action"] == ["TEMPLATE"]
    assert flight["dates"] == ["20270115T060000/20270115T083500"]
    hotel = parse_qs(urlparse(google_calendar_link(events[1])).query)
    assert hotel["dates"] == ["20270115/20270119"]                         # check-in se check-out


def test_ics_file_is_valid():
    from travel_agent.calendar_export import build_ics, trip_events
    ics = build_ics(trip_events(CAL_PREFS, _cal_selection(), CAL_ITINERARY), "t1")
    lines = ics.split("\r\n")
    assert lines[0] == "BEGIN:VCALENDAR" and ics.rstrip().endswith("END:VCALENDAR")
    assert ics.count("BEGIN:VEVENT") == 5
    assert max(len(line.encode("utf-8")) for line in lines) <= 75          # iCalendar line limit
    assert "SUMMARY:🏨 Sea Breeze\\, Calangute\\; Goa" in ics             # comma/semicolon escape
    assert "DTSTART;VALUE=DATE:20270116" in ics                            # Day 2


# ---------------------------------------------------------------- bug fix: jawab ko poochhe gaye sawaal ke hisaab se samjho
def test_same_city_asks_for_both_places(fake_llm):
    from travel_agent.graph import build_graph
    from travel_agent.runner import resume_trip, start_trip

    app, tid = build_graph(), str(uuid.uuid4())
    r = start_trip(app, tid, "Agra to Agra")
    msg = r["payload"]["message"]
    assert "Agra" in msg
    assert "where you are travelling from" in msg and "where you want to go" in msg
    assert r["payload"]["asked"] == ["origin", "destination"]
    r = resume_trip(app, tid, "Agra to Delhi")                 # ab sahi jawab -> plan banega
    assert r["payload"]["type"] == "review"


def test_answer_is_read_as_reply_to_the_question(fake_llm):
    from travel_agent.graph import build_graph
    from travel_agent.runner import resume_trip, start_trip

    app, tid = build_graph(), str(uuid.uuid4())
    r = start_trip(app, tid, "Delhi trip with 2 persons budget 10000")
    assert r["payload"]["asked"] == ["origin", "start_date", "end_date"]
    resume_trip(app, tid, "Agra 25 december 31 december")
    # LLM ko pata hona chahiye ki yeh "kahan se + dates" ka jawab hai
    assert "just asked the user for: origin, start_date, end_date" in _Structured.last_system


# ---------------------------------------------------------------- chhote airports / states (Agra -> Himachal)
def test_state_and_small_city_airports():
    from travel_agent.providers import nearby_hub, to_code
    assert to_code("Himachal") == "KUU,DHM,SLV"          # state ke saare airports
    assert to_code("Agra") == "AGR"
    assert nearby_hub("AGR") == "DEL"
    assert nearby_hub("KUU,DHM,SLV") == "IXC"            # Himachal -> Chandigarh
    assert nearby_hub("DEL") is None                     # bada airport: koi badlav nahi


def _no_flights_from_small_airports(params):
    if "AGR" in params["departure_id"] or "AGR" in params["arrival_id"]:
        raise SerpApiError("Google Flights hasn't returned any results for this query.")
    return FAKE_FLIGHTS


def test_falls_back_to_nearby_big_airport(monkeypatch):
    calls = []
    monkeypatch.setattr(flights, "search", lambda params: calls.append(params) or _no_flights_from_small_airports(params))
    f = flights.search_round_trip(_prefs(origin="Agra", destination="Himachal"), "serpapi")
    assert f["source"] == "live"
    assert f["via"] == {"from": "AGR", "to": "KUU,DHM,SLV", "new_from": "DEL", "new_to": "IXC"}
    assert (calls[-2]["departure_id"], calls[-2]["arrival_id"]) == ("DEL", "IXC")


def test_route_note_shown_in_user_language(fake_llm, monkeypatch):
    from travel_agent.graph import build_graph
    from travel_agent.runner import start_trip

    monkeypatch.setattr(nodes, "TRAVEL_PROVIDER", "serpapi")
    monkeypatch.setattr(flights, "search", _no_flights_from_small_airports)
    monkeypatch.setattr(hotels, "search", lambda params: FAKE_HOTELS)
    monkeypatch.setattr(activities, "search", lambda params: FAKE_SIGHTS)
    r = start_trip(build_graph(), str(uuid.uuid4()), "Agra se Himachal jaana hai")
    sel = r["payload"]["selection"]
    assert sel["live_data"] is True                       # asli data mila, bas bade airport se
    assert "AGR → KUU,DHM,SLV" in sel["route_notes"][0] and "DEL → IXC" in sel["route_notes"][0]
    assert "paas ke bade airports" in sel["route_notes"][0]                # Hinglish user
    assert "DEL → IXC" in FakeLLM.last_human_prompt                       # planner train/road part bhi plan kare


# ---------------------------------------------------------------- famous places (Google Top Sights)
def test_parse_top_sights():
    places = activities._parse_top_sights(FAKE_SIGHTS, {"beaches"})
    assert [x["name"] for x in places] == ["Fort Aguada", "Baga Beach"]     # bina naam wali skip
    fort, beach = places
    assert fort["rating"] == 4.4 and fort["thumbnail"].endswith("fort.jpg") and not fort["match"]
    assert beach["match"] and beach["price"] == "Free"                       # "beach" -> beaches interest


def test_famous_places_from_google(monkeypatch):
    calls = []
    monkeypatch.setattr(activities, "search", lambda params: calls.append(params) or FAKE_SIGHTS)
    places = activities.search_activities(_prefs(destination="Goa", interests=["history"]), "serpapi")
    assert calls[0]["engine"] == "google" and calls[0]["q"] == "top sights in Goa"
    assert places[0]["name"] == "Fort Aguada" and places[0]["source"] == "google"   # fort -> history


def test_famous_places_fall_back_to_built_in_list(monkeypatch):
    def fail(params):
        raise SerpApiError("Your account has run out of searches.")
    monkeypatch.setattr(activities, "search", fail)
    places = activities.search_activities(_prefs(destination="Goa"), "serpapi")
    assert places and places[0]["source"] == "built-in"
    assert activities.search_activities(_prefs(destination="Himachal"), "mock") == []   # LLM khud batayega


def test_tight_budget_uses_budget_daily_rate():
    tight = budget.select_options(_prefs(budget_inr=20000), flights.search_round_trip(_prefs()),
                                  hotels.search_hotels(_prefs())[0])
    roomy = budget.select_options(_prefs(budget_inr=200000), flights.search_round_trip(_prefs()),
                                  hotels.search_hotels(_prefs())[0])
    assert tight["daily"]["tier"] == "budget" and tight["daily"]["rate"] == 1200
    assert roomy["daily"]["tier"] == "mid"
    assert tight["daily"]["days"] == 5 and tight["costs"]["food_local_transport_tickets"] == 1200 * 2 * 5




# ---------------------------------------------------------------- budget mein kaise laayein (savings)
def test_flights_alone_over_budget_warning():
    p = _prefs(budget_inr=5000)
    sel = budget.select_options(p, flights.search_round_trip(p), hotels.search_hotels(p)[0])
    assert sel["warnings"][0]["code"] == "flights_over_budget"
    assert "Sirf flights hi" in budget.warning_texts(sel, "hinglish")[0]


def test_savings_options_when_over_budget():
    from travel_agent import savings
    p = _prefs(origin="Delhi", destination="Jaipur", hotel_type="mid", budget_inr=15000)
    hs = hotels.search_hotels(p)[0]
    sel = budget.select_options(p, flights.search_round_trip(p), hs)
    options = {o["code"]: o for o in savings.savings_options(p, sel, hs)}
    assert set(options) == {"budget_style", "fewer_days", "ground"}
    assert options["budget_style"]["apply"] == {"hotel_type": "budget"}
    assert options["fewer_days"]["apply"]["end_date"] < END
    ground = options["ground"]
    assert ground["apply"] is None and 200 < ground["km"] < 500          # Delhi-Jaipur ~300 km
    assert ground["low"] < ground["high"]
    assert all(o["new_total"] == sel["costs"]["total"] - o["save"] for o in options.values())


def test_no_savings_when_within_budget():
    from travel_agent import savings
    p = _prefs(budget_inr=500000)
    hs = hotels.search_hotels(p)[0]
    sel = budget.select_options(p, flights.search_round_trip(p), hs)
    assert savings.savings_options(p, sel, hs) == []
    assert savings.road_km("Delhi", "Goa") > 1200                        # bahut door: train/bus suggest nahi


def test_apply_saving_replans_with_budget_hotel(fake_llm):
    from travel_agent.graph import build_graph
    from travel_agent.runner import resume_trip, start_trip

    app, tid = build_graph(), str(uuid.uuid4())
    start_trip(app, tid, "Delhi se Goa", prefs={"hotel_type": "premium"})
    r = resume_trip(app, tid, "dates aur budget")
    codes = [o["code"] for o in r["payload"]["selection"]["savings"]]
    assert "budget_style" in codes or r["payload"]["selection"]["costs"]["total"] <= 80000
    r = resume_trip(app, tid, {"action": "change", "text": "", "prefs": {"hotel_type": "budget"}})
    sel = r["payload"]["selection"]
    assert sel["hotel"]["tier"] == "budget" and sel["daily"]["rate"] == 1200