"""Flight availability check before planning, and the yes/no reply to a date suggestion.

All plain code (no LLM): availability comes only from the flight data.
"""

from datetime import date, timedelta
from typing import Optional

from state import TripState
from tools import flight_date_range, flight_dates

# Our trip origins (the flight data also has return legs from destinations, which aren't origins).
TRIP_ORIGINS = ["Vijayawada", "Hyderabad", "Mumbai", "Delhi"]
MAX_SHIFT_DAYS = 7  # how far either side of the requested dates to look for flights

THANK_YOU = ("Thank you for choosing our platform! Whenever you'd like to plan another trip, "
             "just tell me where you'd like to go.")


def _fmt(d: date) -> str:
    return d.strftime("%a %d %b %Y")


def _nearest_dates(out_dates: set[date], ret_dates: set[date], start: date, num_days: int) -> Optional[date]:
    """Closest start date (same trip length) with both flights, within MAX_SHIFT_DAYS. Later wins ties."""
    first, last = flight_date_range()
    for shift in range(1, MAX_SHIFT_DAYS + 1):
        for candidate in (start + timedelta(days=shift), start - timedelta(days=shift)):
            end = candidate + timedelta(days=num_days - 1)
            if (candidate >= max(first, date.today()) and end <= last
                    and candidate in out_dates and end in ret_dates):
                return candidate
    return None


def flight_check(state: TripState) -> dict:
    """Stop before planning if the requested flights don't exist; suggest the nearest dates if possible."""
    origin, city = state["origin"], state["destination"]
    start = date.fromisoformat(state["start_date"])
    num_days = state["num_days"]
    end = start + timedelta(days=num_days - 1)

    if origin.strip().lower() not in {o.lower() for o in TRIP_ORIGINS}:
        return {"flight_message": f"Sorry, we don't have flights from {origin}. We fly from "
                                  f"{', '.join(TRIP_ORIGINS)}. Which city would you like to depart from?"}

    out_dates, ret_dates = flight_dates(origin, city), flight_dates(city, origin)
    if not out_dates or not ret_dates:
        alternatives = [o for o in TRIP_ORIGINS if flight_dates(o, city) and flight_dates(city, o)]
        alt_text = (f" You could fly from {', '.join(alternatives)} instead. "
                    "Would you like to change your departure city?" if alternatives else "")
        return {"flight_message": f"Sorry, we don't have flights between {origin} and {city}.{alt_text}"}

    if start in out_dates and end in ret_dates:
        return {"flight_message": None}  # flights exist: continue planning

    missing = []
    if start not in out_dates:
        missing.append(f"from {origin} to {city} on {_fmt(start)}")
    if end not in ret_dates:
        missing.append(f"back from {city} to {origin} on {_fmt(end)}")
    problem = f"There are no flights {' or '.join(missing)}."

    new_start = _nearest_dates(out_dates, ret_dates, start, num_days)
    if not new_start:
        return {"flight_message": f"{problem} There are no flights within {MAX_SHIFT_DAYS} days of your "
                                  "dates either. Please choose different dates."}
    new_end = new_start + timedelta(days=num_days - 1)
    return {
        "flight_message": (f"{problem} The nearest dates with flights are {_fmt(new_start)} to "
                           f"{_fmt(new_end)} (same {num_days} days). Would you like me to plan your "
                           "trip for those dates? (yes/no)"),
        "date_offer": {"start_date": new_start.isoformat(), "num_days": num_days},
    }


def offer_reply(state: TripState) -> dict:
    """Handle yes/no to a date suggestion: yes = use those dates, no = thank the user and clear the trip."""
    offer = state.get("date_offer") or {}
    if state.get("offer_answer") == "yes" and offer:
        return {"start_date": offer["start_date"], "num_days": offer["num_days"], "date_offer": None}
    trip_fields = ["destination", "origin", "start_date", "num_days", "travellers", "budget",
                   "preferences", "tier_preference", "destination_facts", "facts_city", "facts_context"]
    return {**{f: None for f in trip_fields}, "date_offer": None, "flight_message": THANK_YOU}
