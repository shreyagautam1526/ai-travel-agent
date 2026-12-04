"""Agent ke saare fixed messages, English aur Hinglish dono mein.

User jis bhasha mein likhta hai, LLM use pehchanta hai (prefs["language"]), aur agent usi mein
jawab deta hai. Hindi (Devanagari) users ko fixed messages Hinglish mein milte hain, lekin
itinerary LLM Hindi mein hi likhta hai.
"""

# Planner (LLM) ko kis bhasha mein likhna hai
LANGUAGE_FOR_LLM = {
    "english": "simple English",
    "hinglish": "simple Hinglish (Hindi written in English letters, e.g. 'Subah beach par jaayein')",
    "hindi": "simple Hindi in Devanagari script",
}

TEXTS = {
    "en": {
        # sawaal
        "field_origin": "where you are travelling from",
        "field_destination": "where you want to go",
        "field_start_date": "departure date",
        "field_end_date": "return date",
        "field_budget_inr": "total budget (₹)",
        "ask_missing": "Please tell me: {fields}.",
        # date / budget ki galtiyan
        "bad_date_format": "I couldn't understand the dates. Please use a format like 2027-01-15 or '15 Jan'.",
        "past_date": "The departure date ({start}) has already passed.",
        "end_before_start": "The return date must be after the departure date.",
        "too_long": "Right now I can plan trips of up to {max_nights} nights.",
        "bad_budget": "The budget must be more than 0.",
        "same_city": "Both the starting city and the destination are {city}.",
        # budget aur data
        "no_flights": "No flights found for this route.",
        "no_hotel_fit": "No hotel fits your budget, so I picked the cheapest option.",
        "over_budget": "The estimated total ₹{total:,} is ₹{over:,} more than your budget of ₹{budget:,}. "
                       "Consider changing the dates, hotel type or budget.",
        "flights_over_budget": "Flights alone cost ₹{flights:,}, which is more than your whole budget of "
                               "₹{budget:,}. A train or bus, or a bigger budget, will be needed.",
        "flight_fallback": "Live flight data wasn't available ({reason}), so sample flights are shown.",
        "hotel_fallback": "Live hotel data wasn't available ({reason}), so sample hotels are shown.",
        "live_data": "Prices are live from Google Flights and Google Hotels. Booking is simulated.",
        "nearby_airport": "No flights found for {old}, so I searched from the nearest big airports: {new}. "
                          "You'll need a train, bus or cab between the city and the airport.",
        # review / cancel / booking
        "review_prompt": "Does this plan look good? Type 'approve' to book, 'cancel' to stop, "
                         "or tell me what to change.",
        "cancel_prompt": "No problem, nothing has been booked. What next? Plan a new trip, "
                         "see the previous plan again, or change something in this trip?",
        "cancelled_final": "Okay, nothing has been booked. Let me know when you want to plan a new trip! 👋",
        "booking_failed": "❌ Booking failed: {error}",
        "booked_title": "🎉 Booking confirmed!",
        "simulated_note": "Note: this is a simulated booking. No real ticket or hotel booking was made.",
        # CLI summary
        "s_flights": "✈️ Flights",
        "s_outbound": "Outbound",
        "s_return": "Return",
        "s_hotel": "🏨 Hotel",
        "s_costs": "💰 Estimated cost",
        "s_item": "Item",
        "s_amount": "Amount",
        "s_flights_row": "Flights ({travelers} people)",
        "s_hotel_row": "Hotel",
        "s_daily_row": "Food, local transport, tickets",
        "s_total": "Total",
        "s_budget": "Your budget",
        "nonstop": "non-stop",
        "stops": "{n} stop",
        "per_person": "person",
        "per_night": "night",
        "nights": "nights",
        "rooms": "room(s)",
    },
    "hi": {
        "field_origin": "kahan se jaana hai",
        "field_destination": "kahan jaana hai",
        "field_start_date": "jaane ki date",
        "field_end_date": "wapsi ki date",
        "field_budget_inr": "total budget (₹)",
        "ask_missing": "Mujhe yeh bhi bataiye: {fields}.",
        "bad_date_format": "Dates samajh nahi aayi. Please 2027-01-15 ya '15 Jan' jaisa format use karein.",
        "past_date": "Jaane ki date ({start}) beet chuki hai.",
        "end_before_start": "Wapsi ki date jaane ki date ke baad honi chahiye.",
        "too_long": "Abhi {max_nights} raat tak ke trips hi plan ho sakte hain.",
        "bad_budget": "Budget 0 se zyada hona chahiye.",
        "same_city": "Kahan se aur kahan jaana hai, dono mein {city} aa raha hai.",
        "no_flights": "Is route ke liye flights nahi mili.",
        "no_hotel_fit": "Budget mein koi hotel fit nahi hua, isliye sabse sasta option liya hai.",
        "over_budget": "Estimated total ₹{total:,} aapke budget ₹{budget:,} se ₹{over:,} zyada hai. "
                       "Dates, hotel type ya budget badalne ka sochiye.",
        "flights_over_budget": "Sirf flights hi ₹{flights:,} ki hain, jo aapke poore budget ₹{budget:,} se "
                               "zyada hai. Train/bus lena hoga ya budget badhana hoga.",
        "flight_fallback": "Asli flight data nahi mila ({reason}), isliye sample flights dikh rahi hain.",
        "hotel_fallback": "Asli hotel data nahi mila ({reason}), isliye sample hotels dikh rahe hain.",
        "live_data": "Prices Google Flights aur Google Hotels se (live). Booking simulated hai.",
        "nearby_airport": "{old} ki flights nahi mili, isliye paas ke bade airports se dhoondha: {new}. "
                          "Shehar se airport tak train, bus ya cab se jaana hoga.",
        "review_prompt": "Plan theek hai? 'approve' likho booking ke liye, 'cancel' likho rokne ke liye, "
                         "ya batao kya badalna hai.",
        "cancel_prompt": "Theek hai, koi booking nahi ki gayi. Ab kya karein? Naya trip plan karein, "
                         "pichhla plan dobara dekhein, ya isi trip mein kuch badlein?",
        "cancelled_final": "Theek hai, koi booking nahi ki gayi. Naya trip plan karna ho to batana! 👋",
        "booking_failed": "❌ Booking nahi ho payi: {error}",
        "booked_title": "🎉 Booking confirmed!",
        "simulated_note": "Note: Yeh simulated booking hai, asli ticket ya hotel booking nahi hui hai.",
        "s_flights": "✈️ Flights",
        "s_outbound": "Jaana",
        "s_return": "Wapsi",
        "s_hotel": "🏨 Hotel",
        "s_costs": "💰 Estimated kharcha",
        "s_item": "Item",
        "s_amount": "Amount",
        "s_flights_row": "Flights ({travelers} log)",
        "s_hotel_row": "Hotel",
        "s_daily_row": "Khaana, local transport, tickets",
        "s_total": "Total",
        "s_budget": "Aapka budget",
        "nonstop": "non-stop",
        "stops": "{n} stop",
        "per_person": "person",
        "per_night": "night",
        "nights": "raat",
        "rooms": "room",
    },
}


def lang_key(language) -> str:
    """'english' -> 'en'; 'hinglish' / 'hindi' -> 'hi'. Pata na ho to English."""
    return "hi" if language in ("hinglish", "hindi") else "en"


def t(key: str, language=None, **values) -> str:
    """Message ko user ki bhasha mein do. Example: t("past_date", "hinglish", start="2026-01-01")"""
    return TEXTS[lang_key(language)][key].format(**values)