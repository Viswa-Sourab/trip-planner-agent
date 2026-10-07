"""Input nodes: extract trip fields, check what's missing, ask for it."""

import re
from datetime import date, timedelta
from typing import Literal, Optional

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from guardrails import looks_like_injection
from state import TripState
from tools import flight_date_range

load_dotenv()

MAX_PREFERENCES_CHARS = 200
_CITY_RE = re.compile(r"[A-Za-z][A-Za-z .'-]{1,39}")  # a plain place name, nothing else

llm = ChatOpenAI(model="gpt-5.4-mini", temperature=0)

TRIP_FIELDS = ["destination", "origin", "start_date", "num_days", "travellers", "budget", "preferences",
               "tier_preference"]
# Dates are always required: flights need a start date, hotels need the number of nights.
REQUIRED = ["destination", "origin", "travellers", "start_date", "num_days"]

FIELD_LABELS = {
    "destination": "destination",
    "origin": "departure city",
    "travellers": "number of travellers",
    "start_date": "travel start date",
    "num_days": "trip length in days",
    "valid_dates": "new travel dates (start date and trip length)",
}


class TripRequest(BaseModel):
    """Trip details explicitly stated in the user's latest message."""

    destination: Optional[str] = Field(None, description="Destination city name only, e.g. 'Singapore'")
    origin: Optional[str] = Field(None, description="Departure city name only, e.g. 'Hyderabad'")
    start_date: Optional[str] = Field(None, description="Trip start date as YYYY-MM-DD")
    end_date: Optional[str] = Field(None, description="Trip end date as YYYY-MM-DD, if the user gave one")
    num_days: Optional[int] = Field(None, description="Trip length in days, only if stated as a duration")
    travellers: Optional[int] = Field(None, description="Number of people travelling")
    budget: Optional[int] = Field(None, description="Total budget in INR as a plain number")
    preferences: Optional[str] = Field(None, description="Pace, food, interests, etc.")
    tier_preference: Optional[Literal["budget", "standard", "premium"]] = Field(
        None, description="Price level for flights and hotels, only if the user asks for one")


EXTRACT_PROMPT = """You extract trip details from the user's LATEST message.

Today is {today} ({weekday}).

Rules:
- Only fill a field if the latest message explicitly states it. Otherwise use null. Never guess.
- Already-known details are listed below for context only. Do not repeat them unless the
  latest message states them again or changes them.
- Dates: output YYYY-MM-DD. If no year is given, use the next occurrence on or after today.
  Month names, abbreviations and ordinals in any order all work: "Nov 20th", "20th November",
  "November 20, 2026", "20 Nov".
- Numeric dates are DAY/MONTH (Indian style): "20/11", "20-11-2026" and "20.11.26" all mean
  20 November. Read month/day only if day/month is impossible (e.g. "11/20").
- Relative dates ("tomorrow", "next Friday", "in two weeks") are resolved from today.
- A range sets start_date and end_date (do NOT calculate num_days for ranges):
  "10 Nov to 14 Nov", "Nov 10-14", "10th till 14th November" = start 10 Nov, end 14 Nov.
- An end date on its own ("make it till 25 Nov", "returning 25 Nov") sets only end_date.
- Durations set num_days: "4 days" = 4, "5 nights" = 6, "a week" = 7, "two weeks" / "a fortnight" = 14.
- "the weekend of 21 Nov" = start on that Saturday, end on that Sunday.
  "first week of November" = start 1 Nov, end 7 Nov. "last weekend of November" = start on
  the last Saturday of November, end on the next day.
- Vague timing with no specific day ("sometime in November", "early November", "next month")
  is NOT a date: leave start_date null.
- Travellers: "just me" = 1, "2 of us" / "me and my wife" = 2.
- Budget is in INR: "50000", "50k", "₹50,000" all mean 50000.
- Cities: the city name only, without country or airport.
- tier_preference: "make it cheaper", "cheapest", "budget-friendly", "save money" = budget;
  "mid-range", "standard" = standard; "luxury", "premium", "5-star", "splurge" = premium.
  Only set it when the user asks about price level; never infer it from the budget amount.

Already known: {known}"""

ASK_PROMPT = """You are a friendly trip-planning assistant.
Write ONE short question that asks the user for ALL of these missing details at once: {missing}.

Rules:
- Ask only for the missing details listed. Do not ask about anything already known.
- Do not suggest or invent options (no example cities, dates or prices).
- If it fits naturally, briefly acknowledge what is already known.
- Write dates the way they appear below (e.g. "Thu 12 Nov 2026"), never as YYYY-MM-DD.
{budget_note}{date_note}
Already known: {known}"""


def _fmt_date(value: str) -> str:
    """'2026-11-12' -> 'Thu 12 Nov 2026' for anything shown to the user."""
    return date.fromisoformat(value).strftime("%a %d %b %Y")


def _known(state: TripState) -> str:
    """Summarise trip fields already in state, e.g. 'destination=Singapore, start_date=Thu 12 Nov 2026'."""
    known = [f"{f}={_fmt_date(state[f]) if f == 'start_date' else state[f]}"
             for f in TRIP_FIELDS if state.get(f) is not None]
    return ", ".join(known) or "nothing yet"


def _date_problem(start_date: str, num_days: int) -> Optional[str]:
    """Explain why the dates can't be booked (in the past, or outside the flight data), else None."""
    start = date.fromisoformat(start_date)
    end = start + timedelta(days=num_days - 1)
    first, last = flight_date_range()
    if start < date.today():
        return f"The start date {start:%a %d %b %Y} is in the past."
    if start < first or end > last:
        return (f"Flights are only available from {first:%a %d %b %Y} to {last:%a %d %b %Y}, "
                f"but a {num_days}-day trip starting {start:%a %d %b %Y} ends on {end:%a %d %b %Y}.")
    return None


def _is_valid(field: str, value: object) -> bool:
    """Reject values that make no sense (0 travellers, bad dates) or could smuggle instructions."""
    if field in ("num_days", "travellers", "budget"):
        return isinstance(value, int) and value > 0
    if field == "start_date":
        try:
            date.fromisoformat(str(value))
            return True
        except ValueError:
            return False
    if field in ("destination", "origin"):
        return isinstance(value, str) and bool(_CITY_RE.fullmatch(value.strip()))
    if field == "tier_preference":
        return value in ("budget", "standard", "premium")
    if field == "preferences":  # free text later shown to the itinerary LLM
        return (isinstance(value, str) and value.strip() != ""
                and len(value) <= MAX_PREFERENCES_CHARS and not looks_like_injection(value))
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
    fields = result.model_dump()
    end_date = fields.pop("end_date")
    updates = {
        field: value.strip() if isinstance(value, str) else value
        for field, value in fields.items()
        if value is not None and _is_valid(field, value)
    }
    # Trip length from an end date is arithmetic, so it's done here in code, not by the LLM.
    start = updates.get("start_date") or state.get("start_date")
    if end_date and start and _is_valid("start_date", end_date):
        days = (date.fromisoformat(end_date) - date.fromisoformat(start)).days + 1
        if days >= 1:
            updates["num_days"] = days
    return updates


def check_missing(state: TripState) -> dict:
    """List required fields that are still empty, and reject dates we can't book. Plain code, no LLM."""
    missing = [f for f in REQUIRED if not state.get(f)]
    problem = None
    if state.get("start_date") and state.get("num_days"):
        problem = _date_problem(state["start_date"], state["num_days"])
        if problem:
            missing.append("valid_dates")
    return {"missing_fields": missing, "date_problem": problem}


def ask_clarifying(state: TripState) -> dict:
    """Write one polite question that asks for every missing field at once."""
    missing = ", ".join(FIELD_LABELS.get(f, f) for f in state.get("missing_fields", []))
    budget_note = ("- No budget is known: you may mention in a few words that a budget is optional.\n"
                   if not state.get("budget") else "")
    problem = state.get("date_problem")
    # The date problem is prepended in code below, so the LLM must not restate it.
    date_note = "- The date problem is already explained to the user; do not mention it.\n" if problem else ""
    # The raw user message is deliberately NOT sent here: this node only needs the missing
    # fields, and passing user text let the LLM answer it instead (e.g. "what is 2+3" -> "5").
    reply = llm.invoke([
        ("system", ASK_PROMPT.format(missing=missing, budget_note=budget_note,
                                     date_note=date_note, known=_known(state))),
        ("human", "Write the question now."),
    ])
    question = reply.content.strip()
    return {"clarifying_question": f"{problem} {question}" if problem else question}
