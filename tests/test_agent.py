"""Tests bina API key ke chalte hain: asli LLM ki jagah FakeLLM use hota hai.
Chalane ke liye:  pytest -v"""
import uuid
from datetime import date, timedelta

import pytest
from langchain_core.messages import AIMessage

from travel_agent import budget, nodes
from travel_agent.providers import flights, hotels

START = (date.today() + timedelta(days=30)).isoformat()
END = (date.today() + timedelta(days=34)).isoformat()


# ---------------------------------------------------------------- Fake LLM
# User ke message ke kisi hisse se -> LLM kya "extract" karega
SCRIPT = {
    "delhi se goa": {"origin": "Delhi", "destination": "Goa", "travelers": 2,
                     "interests": ["beaches", "food"]},
    "dates": {"start_date": START, "end_date": END, "budget_inr": 80000},
    "premium": {"hotel_type": "premium"},
}


class _Structured:
    def __init__(self, schema):
        self.schema = schema

    def invoke(self, messages):
        new_message = messages[-1].content.split("NEW message:")[-1].lower()
        values = {}
        for key, extracted in SCRIPT.items():
            if key in new_message:
                values.update(extracted)
        return self.schema(**values)


class FakeLLM:
    def with_structured_output(self, schema):
        return _Structured(schema)

    def invoke(self, messages):
        return AIMessage(content="### Day 1\nBeach pe aaram.\n### Day 2\nFort Aguada.")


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
    sel = budget.select_options(p, flights.search_round_trip(p), hotels.search_hotels(p))
    assert sel["nights"] == 4 and sel["rooms"] == 1
    assert sel["costs"]["total"] <= p["budget_inr"]
    assert sel["warnings"] == []


def test_budget_warns_when_too_low():
    p = _prefs(budget_inr=5000)
    sel = budget.select_options(p, flights.search_round_trip(p), hotels.search_hotels(p))
    assert sel["warnings"]
    assert sel["costs"]["total"] > 5000


def test_hotel_type_is_respected():
    p = _prefs(hotel_type="premium", budget_inr=200000)
    sel = budget.select_options(p, flights.search_round_trip(p), hotels.search_hotels(p))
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
    out = nodes.intake({"user_input": "dates aur budget", "prefs": {"origin": "Delhi", "destination": "Goa"}})
    assert out["prefs"]["origin"] == "Delhi"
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
    assert r["kind"] == "done"
    assert r["state"]["status"] == "cancelled"
    assert not r["state"].get("bookings")