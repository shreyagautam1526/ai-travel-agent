"""Streamlit chat UI.  Chalane ke liye:  streamlit run app.py"""
import re
import uuid

import pandas as pd
import streamlit as st

from travel_agent.calendar_export import build_ics, day_number, google_calendar_link, split_sections, trip_events
from travel_agent.config import DEMO_MAX_ACTIONS, TRAVEL_PROVIDER
from travel_agent.graph import build_graph
from travel_agent.runner import resume_trip, start_trip

st.set_page_config(page_title="AI Travel Agent", page_icon="✈️", layout="centered")

EXAMPLES = {
    "🏖️ Goa beach trip": "Delhi to Goa, 15-19 Jan 2027, 2 people, budget 60000, we love beaches and seafood",
    "🏔️ Manali (Hinglish)": "Delhi se Manali jaana hai, 10 se 14 Feb 2027, 2 log, budget 70000, trekking pasand hai",
    "🏰 Jaipur heritage": "Bangalore to Jaipur, 5-8 Mar 2027, 1 person, budget 35000, history and shopping",
}
INTERESTS = ["beaches", "food", "nature", "trekking", "adventure", "history", "culture", "shopping", "nightlife"]

# App ke buttons aur headings. Agent jis bhasha mein baat kar raha hai, UI bhi usi mein.
UI = {
    "en": {
        "welcome": "Hi! 👋 I'm your AI travel agent. Tell me where you want to go, when, how many people "
                   "and your budget. You can write in English, Hinglish or Hindi.",
        "try": "Or try one of these:",
        "flights": "✈️ Flights", "hotel": "🏨 Hotel", "budget": "💰 Budget",
        "plan": "🗓️ Day-by-day plan", "your_plan": "🗓️ Your plan",
        "outbound": "OUTBOUND", "return": "RETURN", "nonstop": "Non-stop", "stop": "stop",
        "per_person": "person", "per_night": "night", "nights": "nights", "rooms": "room(s)",
        "website": "Hotel website", "reviews": "reviews",
        "total": "Estimated total", "your_budget": "Your budget", "left": "Left over", "over": "Over budget",
        "used": "{pct}% of your budget",
        "chart": ["Flights", "Hotel", "Food & local"],
        "live": "Prices are live from Google Flights and Google Hotels. Booking is simulated.",
        "booked": "🎉 Booking confirmed! (simulated: no real ticket or hotel booking was made)",
        "approve": "✅ Approve & Book", "cancel": "❌ Cancel",
        "new_trip": "🆕 Plan a new trip", "show_plan": "🔁 Show the previous plan",
        "ph_start": "Describe your trip...",
        "ph_review": "Or tell me what to change (e.g. 'make the hotel premium')",
        "ph_cancel": "Or type what to change in this trip (e.g. 'make the budget 80000')",
        "ph_done": "Type a new trip to start a new plan",
        "spinner": "Agent at work: understanding your trip → searching flights and hotels → making a plan ✈️",
        "error": "❌ Error: `{e}`\n\nPlease check the API keys in your .env file.",
        "data_live": "Data: **live prices** (Google Flights + Google Hotels). Booking is simulated.",
        "data_sample": "Data: **sample data**. Booking is simulated.",
        "sidebar_new": "🆕 New trip",
        "steps": "Agent steps: understand the trip → search flights, hotels and places in parallel → "
                 "pick options within budget → day-by-day plan → your approval → booking",
        # preferences
        "prefs_title": "⚙️ Your preferences",
        "prefs_help": "The agent plans around these. Anything you type in the chat wins.",
        "food": "Food", "pace": "Pace", "hotel_type": "Hotel type", "interests": "Interests",
        "opt": {"any": "No preference", "veg": "🥗 Vegetarian", "non-veg": "🍗 Non-veg",
                "relaxed": "🐢 Relaxed", "moderate": "🚶 Moderate", "packed": "🏃 Packed",
                "budget": "Budget", "mid": "Mid-range", "premium": "Premium", "luxury": "Luxury"},
        "apply_prefs": "Apply to this plan",
        "prefs_applied": "⚙️ Use my preferences: {summary}",
        "your_prefs": "Your preferences",
        # calendar
        "calendar": "📅 Add to Google Calendar",
        "cal_out": "✈️ Outbound flight", "cal_ret": "✈️ Return flight", "cal_hotel": "🏨 Hotel stay",
        "cal_ics": "⬇️ Download the whole trip (.ics)",
        "cal_help": "To add every day at once: open Google Calendar → Settings → Import & export → "
                    "import this file.",
        "cal_day": "📅 Add this day to Google Calendar",
        # famous places + rozana kharcha
        "places": "📍 Famous places to visit",
        "places_source": "From Google · ❤️ = matches your interests",
        "daily_calc": "Food, local transport & tickets: ₹{rate:,} × {travelers} people × {days} days (estimate)",
        # budget mein kaise laayein
        "save_title": "💡 How to bring this closer to your budget",
        "save_budget_style": "**Budget hotel + budget daily spend** · save about ₹{save:,} → total ₹{new_total:,}",
        "save_fewer_days": "**One night shorter** (return on {date}) · save about ₹{save:,} → total ₹{new_total:,}",
        "save_ground": "**Train or bus instead of flights** (~{km:,} km) · roughly ₹{low:,}–₹{high:,} per person "
                       "one way · save up to ₹{save:,} → total about ₹{new_total:,}",
        "save_ground_note": "Train/bus fares are only an estimate from the distance. Check real fares and seats:",
        "save_apply": "Apply",
        "save_applied": "💡 Apply saving: {what}",
        "save_names": {"budget_style": "budget hotel + budget daily spend", "fewer_days": "one night shorter"},
        "save_still_over": "Even with these, the trip may stay above budget. A bigger budget may be needed.",
        # demo limit
        "limit": "🙏 This free demo allows {n} agent steps per visit to keep API costs low. "
                 "To try more, run it on your own computer: "
                 "[github.com/shreyagautam1526/ai-travel-agent](https://github.com/shreyagautam1526/ai-travel-agent)",
        "left_steps": "Demo: {left} of {n} agent steps left",
    },
    "hi": {
        "welcome": "Namaste! 🙏 Main aapka AI travel agent hoon. Bataiye kahan jaana hai, kab, kitne log aur "
                   "budget kitna hai. Aap English, Hinglish ya Hindi mein likh sakte hain.",
        "try": "Ya inmein se ek try karo:",
        "flights": "✈️ Flights", "hotel": "🏨 Hotel", "budget": "💰 Budget",
        "plan": "🗓️ Din-ba-din plan", "your_plan": "🗓️ Aapka plan",
        "outbound": "JAANA", "return": "WAPSI", "nonstop": "Non-stop", "stop": "stop",
        "per_person": "person", "per_night": "raat", "nights": "raat", "rooms": "room",
        "website": "Hotel website", "reviews": "reviews",
        "total": "Estimated total", "your_budget": "Aapka budget", "left": "Bachat", "over": "Budget se zyada",
        "used": "Budget ka {pct}% use hoga",
        "chart": ["Flights", "Hotel", "Khaana & local"],
        "live": "Prices Google Flights aur Google Hotels se (live). Booking simulated hai.",
        "booked": "🎉 Booking confirmed! (simulated: asli ticket ya hotel booking nahi hui hai)",
        "approve": "✅ Approve & Book", "cancel": "❌ Cancel",
        "new_trip": "🆕 Naya trip plan karo", "show_plan": "🔁 Pichhla plan dobara dikhao",
        "ph_start": "Apna trip describe karo...",
        "ph_review": "Ya batao kya badalna hai (e.g. 'hotel premium kar do')",
        "ph_cancel": "Ya isi trip mein kya badalna hai, likho (e.g. 'budget 80000 kar do')",
        "ph_done": "Naya trip likho, naya plan shuru ho jayega",
        "spinner": "Agent kaam kar raha hai: details samajhna → flights aur hotels dhoondhna → plan banana ✈️",
        "error": "❌ Error: `{e}`\n\n.env file mein API keys check karein.",
        "data_live": "Data: **live prices** (Google Flights + Google Hotels). Booking simulated hai.",
        "data_sample": "Data: **sample data**. Booking simulated hai.",
        "sidebar_new": "🆕 Naya trip",
        "steps": "Agent ke steps: details samajhna → flights, hotels aur jagahein ek saath dhoondhna → "
                 "budget ke hisaab se chunna → din-ba-din plan → aapki approval → booking",
        "prefs_title": "⚙️ Aapki pasand",
        "prefs_help": "Agent inhi ke hisaab se plan banata hai. Chat mein likhi baat sabse upar.",
        "food": "Khaana", "pace": "Ghoomne ki speed", "hotel_type": "Hotel type", "interests": "Interests",
        "opt": {"any": "Koi bhi", "veg": "🥗 Veg", "non-veg": "🍗 Non-veg",
                "relaxed": "🐢 Aaram se", "moderate": "🚶 Normal", "packed": "🏃 Bhara hua",
                "budget": "Budget", "mid": "Mid-range", "premium": "Premium", "luxury": "Luxury"},
        "apply_prefs": "Is plan par lagao",
        "prefs_applied": "⚙️ Meri pasand use karo: {summary}",
        "your_prefs": "Aapki pasand",
        "calendar": "📅 Google Calendar mein add karo",
        "cal_out": "✈️ Jaane ki flight", "cal_ret": "✈️ Wapsi ki flight", "cal_hotel": "🏨 Hotel stay",
        "cal_ics": "⬇️ Poora trip download karo (.ics)",
        "cal_help": "Saare din ek saath add karne ke liye: Google Calendar → Settings → Import & export → "
                    "yeh file import karo.",
        "cal_day": "📅 Yeh din Google Calendar mein add karo",
        "places": "📍 Ghoomne ki famous jagahein",
        "places_source": "Google se · ❤️ = aapki pasand se match",
        "daily_calc": "Khaana, local transport aur tickets: ₹{rate:,} × {travelers} log × {days} din (andaza)",
        "save_title": "💡 Budget ke kareeb kaise laayein",
        "save_budget_style": "**Budget hotel + kam rozana kharcha** · lagbhag ₹{save:,} bachenge → total ₹{new_total:,}",
        "save_fewer_days": "**Ek raat kam** (wapsi {date} ko) · lagbhag ₹{save:,} bachenge → total ₹{new_total:,}",
        "save_ground": "**Flight ki jagah train ya bus** (~{km:,} km) · lagbhag ₹{low:,}–₹{high:,} per person "
                       "ek taraf · ₹{save:,} tak bachenge → total lagbhag ₹{new_total:,}",
        "save_ground_note": "Train/bus ka kiraya sirf doori se andaza hai. Asli kiraya aur seats yahan dekhein:",
        "save_apply": "Lagao",
        "save_applied": "💡 Bachat lagao: {what}",
        "save_names": {"budget_style": "budget hotel + kam rozana kharcha", "fewer_days": "ek raat kam"},
        "save_still_over": "In sab ke baad bhi trip budget se upar reh sakta hai. Budget badhana pad sakta hai.",
        "limit": "🙏 API ka kharcha kam rakhne ke liye is free demo mein ek visit mein {n} agent steps hi "
                 "ho sakte hain. Aur try karna ho to apne computer par chalao: "
                 "[github.com/shreyagautam1526/ai-travel-agent](https://github.com/shreyagautam1526/ai-travel-agent)",
        "left_steps": "Demo: {n} mein se {left} agent steps bache hain",
    },
}


def U(key: str):
    """UI text current bhasha mein (shuru mein English)."""
    return UI["hi" if ss.get("language") in ("hinglish", "hindi") else "en"][key]


@st.cache_resource
def get_app():
    # Ek hi graph (aur uski memory) saare reruns mein use hoga
    return build_graph()


def new_trip():
    st.session_state.thread_id = str(uuid.uuid4())
    st.session_state.messages = []     # {"role", "kind": text/review/booked, "text", "data"}
    st.session_state.pending = None    # graph kis cheez ka wait kar raha hai (question/review/cancelled)
    st.session_state.done = False
    st.session_state.language = None   # user ki bhasha (agent pehchanta hai)
    # Note: preference form (pref_*) reset nahi hota, taaki agle trip mein bhi wahi pasand rahe


if "thread_id" not in st.session_state:
    new_trip()
ss = st.session_state
ss.setdefault("actions", 0)          # is visit mein agent kitni baar chala (naya trip par reset nahi)


def limit_reached() -> bool:
    return bool(DEMO_MAX_ACTIONS) and ss.actions >= DEMO_MAX_ACTIONS


kind = ss.pending["type"] if ss.pending else None   # abhi graph kis step par ruka hai


# ================================================================ preferences
def form_prefs() -> dict:
    """Sidebar form se sirf woh preferences jo user ne chuni hain ('No preference' chhod kar)."""
    prefs = {}
    for field, key in (("food_pref", "pref_food"), ("pace", "pref_pace"), ("hotel_type", "pref_hotel")):
        if ss.get(key, "any") != "any":
            prefs[field] = ss[key]
    if ss.get("pref_interests"):
        prefs["interests"] = list(ss["pref_interests"])
    return prefs


def prefs_summary(prefs: dict) -> str:
    opt = U("opt")
    parts = [opt[prefs[f]] for f in ("food_pref", "pace", "hotel_type") if prefs.get(f) in opt]
    if prefs.get("interests"):
        parts.append("❤️ " + ", ".join(prefs["interests"]))
    return " · ".join(parts)


# ================================================================ chhote display helpers
def hhmm(t: str) -> str:
    return t[-5:] if t else ""


def duration(minutes) -> str:
    return f"{int(minutes) // 60}h {int(minutes) % 60}m" if minutes else ""


def flight_card(f: dict, label: str):
    with st.container(border=True):
        st.caption(label)
        st.markdown(f"**{f['airline']}** · {f['flight_no']}")
        st.markdown(f"### {hhmm(f['depart'])} → {hhmm(f['arrive'])}")
        stops = U("nonstop") if f["stops"] == 0 else f"{f['stops']} {U('stop')}"
        st.caption(f"{f['from']} → {f['to']} · {f['depart'][:10]} · {duration(f.get('duration_min'))} · {stops}")
        st.markdown(f"**₹{f['price_per_person']:,}** / {U('per_person')}")


def hotel_card(h: dict, sel: dict):
    with st.container(border=True):
        left, right = st.columns([3, 2])
        with left:
            st.markdown(f"**{h['name']}**")
            details = [h["tier"].title()]
            if h.get("rating"):
                details.append(f"⭐ {h['rating']}" + (f" ({h['reviews']:,} {U('reviews')})" if h.get("reviews") else ""))
            if h.get("area"):
                details.append(h["area"])
            st.caption(" · ".join(details))
            if h.get("link"):
                st.markdown(f"[🔗 {U('website')}]({h['link']})")
        with right:
            st.markdown(f"**₹{h['price_per_night']:,}** / {U('per_night')}")
            st.caption(f"{sel['nights']} {U('nights')} × {sel['rooms']} {U('rooms')}")


def budget_view(sel: dict):
    c = sel["costs"]
    left_over = c["budget"] - c["total"]
    m1, m2, m3 = st.columns(3)
    m1.metric(U("total"), f"₹{c['total']:,}")
    m2.metric(U("your_budget"), f"₹{c['budget']:,}")
    m3.metric(U("left") if left_over >= 0 else U("over"), f"₹{abs(left_over):,}",
              delta=f"{'+' if left_over >= 0 else '-'}₹{abs(left_over):,}", delta_color="normal")
    st.progress(min(c["total"] / c["budget"], 1.0) if c["budget"] else 1.0,
                text=U("used").format(pct=round(100 * c["total"] / c["budget"]) if c["budget"] else 100))
    chart = pd.DataFrame(
        {"₹": [c["flights"], c["hotel"], c["food_local_transport_tickets"]]},
        index=U("chart"),
    )
    st.bar_chart(chart, horizontal=True, height=170)
    if sel.get("daily"):
        st.caption(U("daily_calc").format(**sel["daily"]))


def notes_view(sel: dict):
    for w in sel.get("warning_texts", []):
        st.warning(w, icon="⚠️")
    for n in sel.get("route_notes", []) + sel.get("data_notes", []):
        st.info(n, icon="ℹ️")
    if sel.get("live_data"):
        st.success(U("live"), icon="✅")


def places_view(places: list[dict]):
    """Famous jagahein: photo, rating, chhota description. Pehle 6 cards, 3 ki line mein."""
    if not places:
        return
    st.markdown(f"#### {U('places')}")
    if any(p.get("source") == "google" for p in places):
        st.caption(U("places_source"))
    cols = st.columns(3)
    for i, p in enumerate(places[:6]):
        with cols[i % 3]:
            with st.container(border=True):
                if p.get("thumbnail"):
                    st.image(p["thumbnail"])
                st.markdown(f"**{p['name']}**" + (" ❤️" if p.get("match") else ""))
                info = []
                if p.get("rating"):
                    info.append(f"⭐ {p['rating']}" + (f" ({p['reviews']:,})" if isinstance(p.get("reviews"), int) else ""))
                if p.get("price"):
                    info.append(str(p["price"]))
                if info:
                    st.caption(" · ".join(info))
                if p.get("description"):
                    st.caption(p["description"][:110])
                if p.get("link"):
                    st.markdown(f"[🔗 Google]({p['link']})")


def savings_view(sel: dict, active: bool):
    """Budget se upar ho to bachat ke tareeke. Hotel/din wale ek click mein lagte hain (sirf latest plan par)."""
    options = sel.get("savings") or []
    if not options:
        return
    with st.container(border=True):
        st.markdown(f"**{U('save_title')}**")
        for o in options:
            text, button = st.columns([5, 1])
            text.markdown(U(f"save_{o['code']}").format(**o))
            if o.get("apply") and active and button.button(U("save_apply"), key=f"save_{o['code']}_{ss.thread_id}"):
                handle({"action": "change", "text": "", "prefs": o["apply"]},
                       U("save_applied").format(what=U("save_names")[o["code"]]))
            if o["code"] == "ground":
                st.caption(U("save_ground_note") + " [IRCTC](https://www.irctc.co.in) · [redBus](https://www.redbus.in)")
        if sel["costs"]["total"] - sum(o["save"] for o in options) > sel["costs"]["budget"]:
            st.caption(U("save_still_over"))


def itinerary_view(text: str, day_events: dict | None = None):
    """'### Day 1 ...' headings ko tabs mein dikhao. day_events diye hon to har din ka calendar link."""
    intro, sections = split_sections(text)
    if intro:
        st.markdown(intro)
    if not sections:
        return
    labels = []
    for heading, _ in sections:
        n = day_number(heading)
        labels.append(f"Day {n}" if n else heading.rstrip(":")[:18])
    for tab, (heading, body) in zip(st.tabs(labels), sections):
        with tab:
            st.markdown(f"**{heading}**")
            st.markdown(body)
            event = (day_events or {}).get(day_number(heading))
            if event:
                st.markdown(f"[{U('cal_day')}]({google_calendar_link(event)})")


def calendar_view(state: dict, events: list[dict]):
    by_id = {e["id"]: e for e in events}
    st.markdown(f"#### {U('calendar')}")
    c1, c2, c3 = st.columns(3)
    c1.link_button(U("cal_out"), google_calendar_link(by_id["flight-out"]))
    c2.link_button(U("cal_hotel"), google_calendar_link(by_id["hotel"]))
    c3.link_button(U("cal_ret"), google_calendar_link(by_id["flight-return"]))
    city = re.sub(r"[^A-Za-z0-9]+", "-", state["prefs"].get("destination", "trip")).strip("-").lower() or "trip"
    st.download_button(U("cal_ics"), build_ics(events, ss.thread_id[:8]), file_name=f"{city}-trip.ics",
                       mime="text/calendar", key=f"ics_{ss.thread_id}")
    st.caption(U("cal_help"))


def show_review(data: dict, active: bool = False):
    sel = data["selection"]
    summary = prefs_summary(data.get("prefs") or {})
    if summary:
        st.caption(f"{U('your_prefs')}: {summary}")
    st.markdown(f"#### {U('flights')}")
    c1, c2 = st.columns(2)
    with c1:
        flight_card(sel["outbound"], U("outbound"))
    with c2:
        flight_card(sel["return"], U("return"))
    st.markdown(f"#### {U('hotel')}")
    hotel_card(sel["hotel"], sel)
    st.markdown(f"#### {U('budget')}")
    budget_view(sel)
    notes_view(sel)
    savings_view(sel, active)
    places_view(data.get("places") or [])
    st.markdown(f"#### {U('plan')}")
    itinerary_view(data["itinerary"])


def show_booked(state: dict):
    sel, bookings = state["selection"], state["bookings"]
    events = trip_events(state["prefs"], sel, state.get("itinerary", ""))
    st.success(U("booked"))
    m1, m2, m3 = st.columns(3)
    m1.metric("Flight PNR", bookings["flight"]["pnr"])
    m2.metric("Hotel confirmation", bookings["hotel"]["confirmation"])
    m3.metric(U("total"), f"₹{sel['costs']['total']:,}")
    st.caption(f"🏨 {sel['hotel']['name']}")
    calendar_view(state, events)
    st.markdown(f"#### {U('your_plan')}")
    day_events = {int(e["id"].split("-")[1]): e for e in events if e["id"].startswith("day-")}
    itinerary_view(state.get("itinerary", ""), day_events)


def show_message(m: dict):
    with st.chat_message(m["role"]):
        if m["kind"] == "review":
            show_review(m["data"], active=m["data"] is ss.pending)
        elif m["kind"] == "booked":
            show_booked(m["data"])
        else:
            st.markdown(m["text"])


# ================================================================ graph se baat
def add_result(result: dict):
    if result["kind"] == "done":
        ss.pending, ss.done = None, True
        state = result["state"]
        ss.language = (state.get("prefs") or {}).get("language") or ss.language
        if state.get("status") == "booked":
            ss.messages.append({"role": "assistant", "kind": "booked", "data": state})
        else:
            ss.messages.append({"role": "assistant", "kind": "text", "text": result["message"]})
        return
    payload = result["payload"]
    ss.pending = payload
    ss.language = payload.get("language") or ss.language
    if payload["type"] == "review":
        ss.messages.append({"role": "assistant", "kind": "review", "data": payload})
    else:
        ss.messages.append({"role": "assistant", "kind": "text", "text": payload["message"]})


def handle(user_value, shown_text: str):
    if limit_reached():      # public demo: API ka kharcha control mein
        ss.messages.append({"role": "assistant", "kind": "text", "text": U("limit").format(n=DEMO_MAX_ACTIONS)})
        st.rerun()
    if ss.done:              # trip khatam ho chuka tha: naya message = naya trip
        new_trip()
    ss.messages.append({"role": "user", "kind": "text", "text": shown_text})
    ss.actions += 1
    try:
        with st.spinner(U("spinner")):
            if ss.pending is None:
                result = start_trip(get_app(), ss.thread_id, user_value, prefs=form_prefs())
            else:
                result = resume_trip(get_app(), ss.thread_id, user_value)
        add_result(result)
    except Exception as e:
        ss.messages.append({"role": "assistant", "kind": "text", "text": U("error").format(e=e)})
    st.rerun()


# ================================================================ sidebar
with st.sidebar:
    st.header("✈️ AI Travel Agent")
    st.caption(U("data_live") if TRAVEL_PROVIDER == "serpapi" else U("data_sample"))
    if st.button(U("sidebar_new"), width="stretch"):
        new_trip()
        st.rerun()

    st.divider()
    st.subheader(U("prefs_title"))
    st.caption(U("prefs_help"))
    opt = U("opt")
    st.selectbox(U("food"), ["any", "veg", "non-veg"], format_func=opt.get, key="pref_food")
    st.selectbox(U("pace"), ["any", "relaxed", "moderate", "packed"], format_func=opt.get, key="pref_pace")
    st.selectbox(U("hotel_type"), ["any", "budget", "mid", "premium", "luxury"], format_func=opt.get,
                 key="pref_hotel")
    st.multiselect(U("interests"), INTERESTS, key="pref_interests")
    if kind in ("review", "cancelled"):
        chosen = form_prefs()
        if st.button(U("apply_prefs"), width="stretch", disabled=not chosen):
            handle({"action": "change", "text": "", "prefs": chosen},
                   U("prefs_applied").format(summary=prefs_summary(chosen)))

    st.divider()
    if DEMO_MAX_ACTIONS:
        st.caption(U("left_steps").format(left=max(DEMO_MAX_ACTIONS - ss.actions, 0), n=DEMO_MAX_ACTIONS))
    st.caption(U("steps"))
    st.caption(f"Thread: `{ss.thread_id[:8]}`")

# ================================================================ chat
with st.chat_message("assistant"):
    st.markdown(U("welcome"))
    if not ss.messages:
        st.caption(U("try"))
        cols = st.columns(len(EXAMPLES))
        for col, (label, text) in zip(cols, EXAMPLES.items()):
            if col.button(label, width="stretch"):
                handle(text, text)

for m in ss.messages:
    show_message(m)

# ---------------- latest step ke buttons
placeholder = U("ph_start")

if kind == "review":
    c1, c2 = st.columns(2)
    if c1.button(U("approve"), type="primary", width="stretch"):
        handle({"action": "approve"}, U("approve"))
    if c2.button(U("cancel"), width="stretch"):
        handle({"action": "cancel"}, U("cancel"))
    placeholder = U("ph_review")

elif kind == "cancelled":
    c1, c2 = st.columns(2)
    if c1.button(U("new_trip"), type="primary", width="stretch"):
        new_trip()
        st.rerun()
    if c2.button(U("show_plan"), width="stretch"):
        handle({"action": "back"}, U("show_plan"))
    placeholder = U("ph_cancel")

elif ss.done:
    if st.button(U("new_trip"), type="primary"):
        new_trip()
        st.rerun()
    placeholder = U("ph_done")

if prompt := st.chat_input(placeholder):
    if kind in ("review", "cancelled"):
        handle({"action": "change", "text": prompt}, prompt)
    else:
        handle(prompt, prompt)