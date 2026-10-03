"""Input nodes: extract trip fields, check what's missing, ask for it."""

from datetime import date
from typing import Optional

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from state import TripState

load_dotenv()

llm = ChatOpenAI(model="gpt-5.4-mini", temperature=0)

TRIP_FIELDS = ["destination", "origin", "start_date", "num_days", "travellers", "budget", "preferences"]
REQUIRED = ["destination", "origin", "travellers"]  # plus start_date OR num_days

FIELD_LABELS = {
    "destination": "destination",
    "origin": "departure city",
    "travellers": "number of travellers",
    "dates_or_days": "travel dates or number of days",
}


class TripRequest(BaseModel):
    """Trip details explicitly stated in the user's latest message."""

    destination: Optional[str] = Field(None, description="Destination city name only, e.g. 'Singapore'")
    origin: Optional[str] = Field(None, description="Departure city name only, e.g. 'Hyderabad'")
    start_date: Optional[str] = Field(None, description="Trip start date as YYYY-MM-DD")
    num_days: Optional[int] = Field(None, description="Trip length in days, counting first and last day")
    travellers: Optional[int] = Field(None, description="Number of people travelling")
    budget: Optional[int] = Field(None, description="Total budget in INR as a plain number")
    preferences: Optional[str] = Field(None, description="Pace, food, interests, etc.")


EXTRACT_PROMPT = """You extract trip details from the user's LATEST message.

Today is {today} ({weekday}).

Rules:
- Only fill a field if the latest message explicitly states it. Otherwise use null. Never guess.
- Already-known details are listed below for context only. Do not repeat them unless the
  latest message states them again or changes them.
- Dates: output YYYY-MM-DD. If no year is given, use the next upcoming occurrence of that date.
  Resolve relative dates like "next Friday" from today's date.
- A date range sets start_date and num_days, counting both days: "10 Nov to 14 Nov" = 5 days.
- Travellers: "just me" = 1, "2 of us" / "me and my wife" = 2.
- Budget is in INR: "50000", "50k", "₹50,000" all mean 50000.
- Cities: the city name only, without country or airport.

Already known: {known}"""

ASK_PROMPT = """You are a friendly trip-planning assistant.
Write ONE short question that asks the user for ALL of these missing details at once: {missing}.

Rules:
- Ask only for the missing details listed. Do not ask about anything already known.
- Do not suggest or invent options (no example cities, dates or prices).
- If it fits naturally, briefly acknowledge what is already known.
{budget_note}
Already known: {known}"""


def _known(state: TripState) -> str:
    """Summarise trip fields already in state, e.g. 'destination=Singapore, budget=50000'."""
    known = [f"{f}={state[f]}" for f in TRIP_FIELDS if state.get(f) is not None]
    return ", ".join(known) or "nothing yet"


def _is_valid(field: str, value: object) -> bool:
    """Reject values the LLM may return that make no sense (e.g. 0 travellers, bad dates)."""
    if field in ("num_days", "travellers", "budget"):
        return isinstance(value, int) and value > 0
    if field == "start_date":
        try:
            date.fromisoformat(str(value))
            return True
        except ValueError:
            return False
    return isinstance(value, str) and value.strip() != ""


def extract_fields(state: TripState) -> dict:
    """Pull trip fields from the latest message; never overwrite known values with None."""
    today = date.today()
    extractor = llm.with_structured_output(TripRequest)
    result: TripRequest = extractor.invoke([
        ("system", EXTRACT_PROMPT.format(
            today=today.isoformat(), weekday=today.strftime("%A"), known=_known(state))),
        ("human", state.get("user_message", "")),
    ])
    return {
        field: value.strip() if isinstance(value, str) else value
        for field, value in result.model_dump().items()
        if value is not None and _is_valid(field, value)
    }


def check_missing(state: TripState) -> dict:
    """List required fields that are still empty. Plain code, no LLM."""
    missing = [f for f in REQUIRED if not state.get(f)]
    if not state.get("start_date") and not state.get("num_days"):
        missing.append("dates_or_days")
    return {"missing_fields": missing}


def ask_clarifying(state: TripState) -> dict:
    """Write one polite question that asks for every missing field at once."""
    missing = ", ".join(FIELD_LABELS.get(f, f) for f in state.get("missing_fields", []))
    budget_note = ("- No budget is known: you may mention in a few words that a budget is optional."
                   if not state.get("budget") else "")
    reply = llm.invoke([
        ("system", ASK_PROMPT.format(missing=missing, budget_note=budget_note, known=_known(state))),
        ("human", state.get("user_message", "")),
    ])
    return {"clarifying_question": reply.content.strip()}
