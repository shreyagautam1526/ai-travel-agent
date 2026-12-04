"""Graph state aur user preferences ka structure."""
import operator
from typing import Annotated, Literal, Optional, TypedDict

from pydantic import BaseModel, Field


class TripPrefs(BaseModel):
    """LLM user ke message se yeh fields nikalta hai (structured output)."""

    origin: Optional[str] = Field(None, description="Departure city, e.g. 'Delhi'")
    destination: Optional[str] = Field(None, description="Destination city, e.g. 'Goa'")
    start_date: Optional[str] = Field(None, description="Trip start date, YYYY-MM-DD")
    end_date: Optional[str] = Field(None, description="Trip end (return) date, YYYY-MM-DD")
    travelers: Optional[int] = Field(None, description="Number of adult travellers")
    budget_inr: Optional[int] = Field(
        None, description="Total budget for the whole group in INR, as an integer"
    )
    interests: list[str] = Field(
        default_factory=list,
        description="e.g. beaches, food, trekking, history, nightlife, shopping, nature",
    )
    hotel_type: Optional[Literal["budget", "mid", "premium", "luxury"]] = None
    food_pref: Optional[Literal["veg", "non-veg", "any"]] = None
    pace: Optional[Literal["relaxed", "moderate", "packed"]] = None


# Yeh fields ke bina planning shuru nahi hogi
REQUIRED_FIELDS = ["origin", "destination", "start_date", "end_date", "budget_inr"]

FIELD_LABELS = {
    "origin": "kahan se jaana hai",
    "destination": "kahan jaana hai",
    "start_date": "jaane ki date",
    "end_date": "wapsi ki date",
    "budget_inr": "total budget (₹)",
}


class TripState(TypedDict, total=False):
    user_input: str          # user ka latest message
    prefs: dict              # TripPrefs as dict
    missing: list[str]       # required fields jo abhi nahi mile
    problems: list[str]      # galat dates jaise issues
    flights: dict            # {"outbound": [...], "return": [...]}
    hotels: list
    activities: list
    selection: dict          # chuni hui flights + hotel + cost breakdown
    itinerary: str           # LLM ka banaya day-wise plan
    # Review mein user ke saare changes. operator.add reducer naye items ko
    # purani list mein jodta hai, taaki pichhle changes bhi yaad rahein.
    feedback: Annotated[list[str], operator.add]
    bookings: dict
    final_message: str
    status: str