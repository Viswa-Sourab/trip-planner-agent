"""Render the trip plan's fixed sections in Python: summary, flights and hotel, weather lines,
costs and destination facts.

Only the day-by-day activities come from the LLM. Everything with a number in it is written
here, so prices and times are exact and formatted consistently (e.g. INR 18,139).
"""

from datetime import date, timedelta
from typing import Optional

SAMPLE_DATA_NOTE = ("_Note: flight and hotel details (times and prices) are sample data for demonstration. "
                    "Confirm them with the airline and hotel when booking._")

COST_LABELS = [
    ("outbound_flight_per_person", "Outbound flight (per person)"),
    ("return_flight_per_person", "Return flight (per person)"),
    ("flights_total", "Flights total"),
    ("hotel_per_night", "Hotel per night"),
    ("hotel_total", "Hotel total"),
    ("daily_spend_estimate_per_person", "Food & local transport estimate (per person per day)"),
    ("daily_spend_total_estimate", "Food & local transport estimate total"),
]


def inr(amount: Optional[float]) -> str:
    """INR 18,139 (or 'unavailable')."""
    return "unavailable" if amount is None else f"INR {amount:,.0f}"


def fmt_date(d: date) -> str:
    return d.strftime("%a %d %b %Y")


def trip_dates(start_date: str, num_days: int) -> list[date]:
    """Every calendar day of the trip, first to last."""
    start = date.fromisoformat(start_date)
    return [start + timedelta(days=i) for i in range(num_days)]


def fixed_events(state: dict) -> dict[date, list[str]]:
    """Flights and hotel times that each day must be planned around."""
    events: dict[date, list[str]] = {}
    flights = state.get("flights", [])
    hotel = (state.get("hotels") or [None])[0]
    if flights:
        out = flights[0]
        dep = date.fromisoformat(out["date"])
        arr = dep + timedelta(days=out.get("arrival_day_offset", 0))
        events.setdefault(dep, []).append(
            f"Flight {out['airline']} departs {out['origin']} at {out['departure_time']}")
        events.setdefault(arr, []).append(f"Lands in {out['destination']} at {out['arrival_time']} local time")
        if hotel:
            events[arr].append(f"Hotel check-in from {hotel['check_in']} at {hotel['name']}")
    if len(flights) > 1:
        ret = flights[1]
        day = date.fromisoformat(ret["date"])
        if hotel:
            events.setdefault(day, []).append(f"Hotel check-out by {hotel['check_out']}")
        events.setdefault(day, []).append(
            f"Return flight {ret['airline']} departs {ret['origin']} at {ret['departure_time']} "
            f"(lands {ret['destination']} {ret['arrival_time']})")
    return events


def _weather_line(weather: dict, index: int) -> str:
    """One weather line for day `index`, worded by source (forecast vs last year's data)."""
    days = weather.get("days") or []
    if "error" in weather or index >= len(days):
        return "_Weather: unavailable._"
    d = days[index]
    label = "Forecast" if weather.get("source") == "forecast" else "Typical weather (same date last year)"
    # One decimal, as the tool returns it, so the figures match the weather data exactly.
    return (f"_{label}: {d['temp_max_c']:.1f}°C / {d['temp_min_c']:.1f}°C, "
            f"{d['precipitation_mm']:.1f} mm rain._")


def render_summary(state: dict) -> str:
    """Opening paragraph: who, where, when, which tier, and a weather caveat."""
    dates = trip_dates(state["start_date"], state["num_days"])
    nights = state.get("cost_breakdown", {}).get("nights")
    hotel = (state.get("hotels") or [None])[0]
    people = f"{state['travellers']} traveller{'s' if state['travellers'] != 1 else ''}"
    stay = f", {nights} night{'s' if nights != 1 else ''} at {hotel['name']}" if hotel and nights else ""
    lines = [
        "## Trip summary",
        f"{(state.get('tier') or 'standard').title()}-tier trip from {state['origin']} to "
        f"{state['destination']} for {people}: {fmt_date(dates[0])} to {fmt_date(dates[-1])} "
        f"({len(dates)} days{stay}).",
    ]
    if state.get("preferences"):
        lines.append(f"Preferences: {state['preferences']}.")
    if str(state.get("weather", {}).get("source", "")).startswith("historical"):
        lines.append("Weather shown is typical weather from the same dates last year, not a forecast.")
    return "\n".join(lines)


def render_bookings(state: dict) -> str:
    """Flights table, hotel details and any booking notes."""
    lines = ["## Flights and hotel", "",
             "| Flight | Departs | Arrives | Duration | Price per person |",
             "|---|---|---|---|---:|"]
    for f in state.get("flights", []):
        dep = date.fromisoformat(f["date"])
        arr = dep + timedelta(days=f.get("arrival_day_offset", 0))
        next_day = " (next day)" if f.get("arrival_day_offset") else ""
        stops = "nonstop" if not f.get("stops") else f"{f['stops']} stop"
        lines.append(f"| {f['airline']} {f['id']} | {f['origin']}, {fmt_date(dep)} {f['departure_time']} | "
                     f"{f['destination']}, {fmt_date(arr)} {f['arrival_time']}{next_day} | "
                     f"{f['duration']}, {stops} | {inr(f['price_inr'])} |")
    if not state.get("flights"):
        lines.append("| Flights unavailable | | | | |")
    lines.append("_Times are local at each airport._")

    hotel = (state.get("hotels") or [None])[0]
    costs = state.get("cost_breakdown", {})
    lines.append("")
    if hotel:
        lines.append(f"**Hotel:** {hotel['name']} ({hotel['star_rating']}-star, {hotel['area']}): "
                     f"{costs.get('nights')} nights from {fmt_date(date.fromisoformat(costs['hotel_check_in_date']))} "
                     f"to {fmt_date(date.fromisoformat(costs['hotel_check_out_date']))}, {costs.get('rooms')} room(s), "
                     f"{inr(hotel['price_per_night_inr'])} per night. Check-in from {hotel['check_in']}, "
                     f"check-out by {hotel['check_out']}.")
    elif costs.get("nights") == 0:
        lines.append("**Hotel:** not needed (same-day trip).")
    else:
        lines.append("**Hotel:** unavailable.")
    for note in state.get("booking_notes", []):
        lines.append(f"- Note: {note}")
    return "\n".join(lines)


def render_days(state: dict, day_plans: list[dict]) -> str:
    """Day sections: Python adds the date and weather, the LLM supplied title and activities."""
    lines = ["## Day-by-day plan"]
    weather = state.get("weather", {})
    for i, day in enumerate(trip_dates(state["start_date"], state["num_days"])):
        plan = day_plans[i] if i < len(day_plans) else {"title": "", "activities": []}
        # The heading already shows the date; drop it if the LLM repeated it in the title.
        title = (plan.get("title") or "").replace(fmt_date(day), "").strip(" -—:,")
        title = f": {title}" if title else ""
        lines.append(f"\n### Day {i + 1}, {fmt_date(day)}{title}")
        lines += [f"- {a}" for a in plan.get("activities") or ["Plan unavailable for this day."]]
        lines.append(_weather_line(weather, i))
    return "\n".join(lines)


def render_costs(state: dict, budget_status: str) -> str:
    """Cost table and the budget status line, all computed in Python earlier."""
    costs = state.get("cost_breakdown", {})
    lines = ["## Cost breakdown", "", "| Item | Amount |", "|---|---:|"]
    for key, label in COST_LABELS:
        if key in costs:
            lines.append(f"| {label} | {inr(costs[key])} |")
    lines.append(f"| **Total** | **{inr(state.get('total_cost'))}** |")
    lines += ["", f"**Budget:** {budget_status}"]
    return "\n".join(lines)


def _nest_headings(text: str) -> str:
    """Make any headings inside the facts summary sub-headings of 'Destination facts'."""
    return "\n".join(f"### {line.lstrip('#').strip()}" if line.startswith("#") else line
                     for line in text.splitlines())


def render_plan(state: dict, day_plans: list[dict], budget_status: str) -> str:
    """The full plan, in the order users read it."""
    facts = _nest_headings(state.get("destination_facts")
                           or "No destination information is available in our documents.")
    return "\n\n".join([
        render_summary(state),
        render_bookings(state),
        render_days(state, day_plans),
        render_costs(state, budget_status),
        f"## Destination facts\n\n{facts}",
        SAMPLE_DATA_NOTE,
    ])
