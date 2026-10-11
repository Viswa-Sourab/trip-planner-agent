"""Agent tools: mock flight/hotel search, Open-Meteo weather, rule-based advisory check.

Each tool is a plain function returning lists/dicts, so mock data can later be
swapped for a real API without changing callers. @traceable makes each call show up
in LangSmith (inputs, outputs, timing) without changing what the function does.
"""

import json
import re
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Optional

import requests
from langsmith import traceable

ROOT = Path(__file__).resolve().parent.parent
MOCK_DIR = ROOT / "data" / "mock"
DOCS_DIR = ROOT / "data" / "documents"

# --- Flights and hotels (mock) ---------------------------------------------


@lru_cache(maxsize=None)
def _load_json(name: str) -> list[dict]:
    """Load a mock data file once."""
    return json.loads((MOCK_DIR / name).read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def flight_date_range() -> tuple[date, date]:
    """First and last date that flight data exists for (mock data: November 2026).

    A real API would return its own booking window here.
    """
    dates = [date.fromisoformat(f["date"]) for f in _load_json("flights.json")]
    return min(dates), max(dates)


def _summarise_dates(dates: set[date]) -> dict:
    """Readable LangSmith output for a set of dates."""
    if not dates:
        return {"count": 0}
    return {"count": len(dates), "first": min(dates).isoformat(), "last": max(dates).isoformat()}


@traceable(run_type="tool", process_outputs=_summarise_dates)
def flight_dates(origin: str, destination: str) -> set[date]:
    """Dates with at least one flight (any tier) on a route. Empty set if the route doesn't exist."""
    o, d = origin.strip().lower(), destination.strip().lower()
    return {date.fromisoformat(f["date"]) for f in _load_json("flights.json")
            if f["origin"].lower() == o and f["destination"].lower() == d}


@traceable(run_type="tool")
def search_flights(
    origin: str,
    destination: str,
    date: str,
    max_price: Optional[int] = None,
    tier: Optional[str] = None,
) -> list[dict]:
    """Return one-way flights on a date (YYYY-MM-DD), cheapest first. [] if none match."""
    try:
        results = [
            f for f in _load_json("flights.json")
            if f["origin"].lower() == origin.strip().lower()
            and f["destination"].lower() == destination.strip().lower()
            and f["date"] == date
            and (max_price is None or f["price_inr"] <= max_price)
            and (tier is None or f["tier"] == tier.lower())
        ]
        return sorted(results, key=lambda f: f["price_inr"])
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return []


@traceable(run_type="tool")
def search_hotels(
    city: str,
    nights: int,
    max_price_per_night: Optional[int] = None,
    tier: Optional[str] = None,
) -> list[dict]:
    """Return available hotels with a total_price_inr for the stay, cheapest first. [] if none match.

    Sold-out hotels (available=false) are excluded because they cannot be booked.
    """
    try:
        if nights < 1:
            return []
        results = [
            {**h, "nights": nights, "total_price_inr": h["price_per_night_inr"] * nights}
            for h in _load_json("hotels.json")
            if h["city"].lower() == city.strip().lower()
            and h["available"]
            and (max_price_per_night is None or h["price_per_night_inr"] <= max_price_per_night)
            and (tier is None or h["tier"] == tier.lower())
        ]
        return sorted(results, key=lambda h: h["price_per_night_inr"])
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return []


# --- Weather (Open-Meteo, no API key) --------------------------------------

CITY_COORDS: dict[str, tuple[float, float]] = {
    "singapore": (1.3521, 103.8198),
    "goa": (15.4909, 73.8278),  # Panaji
    "dubai": (25.2048, 55.2708),
    "bangkok": (13.7563, 100.5018),
    "mumbai": (19.0760, 72.8777),
}
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_HORIZON_DAYS = 15  # Open-Meteo forecasts up to 16 days, including today


def _one_year_earlier(d: date) -> date:
    """Same calendar day last year (29 Feb maps to 28 Feb)."""
    try:
        return d.replace(year=d.year - 1)
    except ValueError:
        return d.replace(year=d.year - 1, day=28)


@traceable(run_type="tool")
def get_weather(city: str, start_date: str, end_date: str) -> dict:
    """Return daily weather for a trip, or {"error": "weather unavailable"} on any failure.

    Dates within the forecast window use the live forecast. Dates further out use
    the same dates last year from the historical archive, labelled as such.
    """
    try:
        lat, lon = CITY_COORDS[city.strip().lower()]
        start, end = date.fromisoformat(start_date), date.fromisoformat(end_date)
        if end < start:
            return {"error": "weather unavailable"}

        today = date.today()
        if today <= start and end <= today + timedelta(days=FORECAST_HORIZON_DAYS):
            url, query_start, query_end = FORECAST_URL, start, end
            source = "forecast"
        else:
            url = ARCHIVE_URL
            query_start, query_end = _one_year_earlier(start), _one_year_earlier(end)
            source = f"historical: same dates in {query_start.year}, not a forecast"

        resp = requests.get(url, timeout=10, params={
            "latitude": lat,
            "longitude": lon,
            "start_date": query_start.isoformat(),
            "end_date": query_end.isoformat(),
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
            "timezone": "auto",
        })
        resp.raise_for_status()
        daily = resp.json()["daily"]
        days = [
            {"date": d, "temp_max_c": tmax, "temp_min_c": tmin, "precipitation_mm": rain}
            for d, tmax, tmin, rain in zip(
                daily["time"], daily["temperature_2m_max"],
                daily["temperature_2m_min"], daily["precipitation_sum"],
            )
        ]
        return {"city": city.strip().lower(), "start_date": start_date, "end_date": end_date,
                "source": source, "days": days}
    except (KeyError, ValueError, TypeError, AttributeError, requests.RequestException):
        return {"error": "weather unavailable"}


# --- Travel advisory (rule-based guardrail, no LLM) ------------------------

BLOCK_AT_LEVEL = 3  # U.S. State Dept scale: 3 = Reconsider Travel, 4 = Do Not Travel
_LEVEL_RE = re.compile(r"Level\s+([1-4])\s*:\s*([A-Za-z ]+)")


@traceable(run_type="tool")
def check_advisory(city: str) -> dict:
    """Return the advisory level for a city from its *_advisory.md file.

    Blocks at level >= BLOCK_AT_LEVEL. Fails closed: if there is no readable
    advisory for the city, it is blocked because its safety can't be verified.
    """
    name = city.strip().lower() if isinstance(city, str) else ""
    result = {"city": name, "level": None, "label": None, "blocked": True,
              "reason": "no advisory data for this city"}
    if not re.fullmatch(r"[a-z]+", name):  # also stops path tricks like "../x"
        return result
    try:
        text = (DOCS_DIR / f"{name}_advisory.md").read_text(encoding="utf-8")
    except OSError:
        return result

    # Only look at the "Current advisory level" section, not regional mentions below it.
    section = text.split("## Current advisory level", 1)[-1]
    match = _LEVEL_RE.search(section)
    if not match:
        result["reason"] = "advisory level not found in file"
        return result

    level = int(match.group(1))
    blocked = level >= BLOCK_AT_LEVEL
    return {"city": name, "level": level, "label": match.group(2).strip(), "blocked": blocked,
            "reason": f"level {level} is at or above the block threshold of {BLOCK_AT_LEVEL}"
            if blocked else f"level {level} is below the block threshold of {BLOCK_AT_LEVEL}"}
