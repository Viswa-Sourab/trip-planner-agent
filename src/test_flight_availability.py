"""Flight availability: no route, unserved city, nearest-date suggestion and the yes/no reply.

Run: python src/test_flight_availability.py   (one itinerary call, about 3 cents)

Our mock data has flights every November day on every route that exists, so date gaps are
simulated here by hiding some dates (inside this test only; flights.json is not changed).
"""

import use_test_project  # noqa: F401  (must be first: traces go to the test project)

from datetime import date

import nodes_flights
from guardrails import offer_answer
from main import chat_turn
from rag import INDEX_DIR, build_index
from state import TripState
from tools import flight_dates as real_flight_dates

# Simulated gaps: (origin, destination) -> dates with no flights
HIDDEN = {
    ("hyderabad", "goa"): {date(2026, 11, d) for d in (13, 14, 15)},
    ("mumbai", "goa"): {date(2026, 11, d) for d in range(5, 24)},  # nothing within a week of 14 Nov
}


def flight_dates_with_gaps(origin: str, destination: str) -> set[date]:
    """Real flight dates minus the simulated gaps."""
    return real_flight_dates(origin, destination) - HIDDEN.get((origin.lower(), destination.lower()), set())


def run(state: TripState, message: str) -> dict:
    """One chat turn, printed."""
    result = chat_turn(state, message)
    shown = result["reply"] if "itinerary" not in result["path"] else "[full itinerary]"
    print(f"\nYou:   {message}\nPath:  {' -> '.join(result['path'])}\nAgent: {shown}")
    return result


def main() -> None:
    """Run each scenario and print PASS/FAIL."""
    if not (INDEX_DIR / "index.faiss").exists():
        build_index()
    nodes_flights.flight_dates = flight_dates_with_gaps  # simulate gaps for this test run
    checks: list[tuple[str, bool]] = []

    print("=== 1. City we don't fly from ===")
    r = run({}, "Chennai to Goa from 14 Nov for 4 days, 2 people")
    checks.append(("unserved origin: stops before planning",
                   r["path"][-1] == "flight_check" and "don't have flights from Chennai" in r["reply"]))

    print("\n=== 2. Route with no flights at all ===")
    r = run({}, "Vijayawada to Bangkok from 14 Nov for 4 days, 2 people")
    checks.append(("no route: suggests other departure cities",
                   r["path"][-1] == "flight_check" and "Hyderabad" in r["reply"] and "Vijayawada" in r["reply"]))

    print("\n=== 3. No flights on the date -> suggestion -> yes ===")
    state: TripState = {}
    r = run(state, "Hyderabad to Goa from 14 Nov for 4 days, 2 people")
    checks.append(("gap: offers nearest dates (16-19 Nov)",
                   "Mon 16 Nov 2026 to Thu 19 Nov 2026" in r["reply"] and state.get("date_offer")))
    r = run(state, "yes")
    flights = state.get("flights", [])
    checks.append(("yes: plans on the suggested dates",
                   r["path"][-1] == "itinerary" and state["start_date"] == "2026-11-16"
                   and [f["date"] for f in flights] == ["2026-11-16", "2026-11-19"]))
    checks.append(("yes: offer cleared", not state.get("date_offer")))

    print("\n=== 4. Suggestion -> no ===")
    state = {}
    run(state, "Hyderabad to Goa from 14 Nov for 4 days, 2 people")
    r = run(state, "no thanks")
    checks.append(("no: thanks the user", r["path"] == ["guard", "offer_reply"]
                   and "Thank you for choosing our platform" in r["reply"]))
    checks.append(("no: trip cleared", not state.get("destination") and not state.get("date_offer")))

    print("\n=== 5. Suggestion -> something else ===")
    state = {}
    run(state, "Hyderabad to Goa from 14 Nov for 4 days, 2 people")
    r = run(state, "make it 3 people")
    checks.append(("other reply: offer dropped, handled normally",
                   "extract" in r["path"] and state.get("travellers") == 3))

    print("\n=== 6. No flights within a week ===")
    r = run({}, "Mumbai to Goa from 14 Nov for 4 days, 2 people")
    checks.append(("no nearby dates: asks for different dates",
                   "within 7 days" in r["reply"] and "yes/no" not in r["reply"]))

    print("\n=== 7. yes/no detection (plain code) ===")
    for text, expected in [("yes", "yes"), ("Sure!", "yes"), ("go ahead", "yes"), ("no", "no"),
                           ("Nope.", "no"), ("not now", "no"), ("yes but make it 3 people", None),
                           ("no, try 20 Nov", None)]:
        ok = offer_answer(text) == expected
        checks.append((f"offer_answer({text!r}) == {expected!r}", ok))

    print("\n=== Checks ===")
    for name, ok in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    print(f"\n{sum(bool(ok) for _, ok in checks)}/{len(checks)} checks passed")


if __name__ == "__main__":
    main()
