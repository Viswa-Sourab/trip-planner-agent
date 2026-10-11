"""Date handling: many phrasings of November 2026 dates, plus dates we can't book.

Run: python src/test_dates.py   (extract + check_missing only; no itinerary calls)
Note: expectations assume the test runs before November 2026 ("20 Nov" = 20 Nov 2026).
"""

import use_test_project  # noqa: F401  (must be first: traces go to the test project)

from datetime import date, timedelta

from nodes_input import ask_clarifying, check_missing, extract_fields
from state import TripState

BASE: TripState = {"destination": "Goa", "origin": "Delhi", "travellers": 2}
TOMORROW = (date.today() + timedelta(days=1)).isoformat()

# (user turns, expected start_date, expected num_days, expect a date problem)
CASES: list[tuple[list[str], str | None, int | None, bool]] = [
    (["from 20 Nov to 23 Nov"], "2026-11-20", 4, False),
    (["Nov 20th-23rd"], "2026-11-20", 4, False),
    (["20/11 to 23/11"], "2026-11-20", 4, False),
    (["20-11-2026 for 3 days"], "2026-11-20", 3, False),
    (["20.11.26, 4 days"], "2026-11-20", 4, False),
    (["November 20, 2026 for a week"], "2026-11-20", 7, False),
    (["20th November for 5 nights"], "2026-11-20", 6, False),
    (["the weekend of 21 Nov"], "2026-11-21", 2, False),
    (["first week of November"], "2026-11-01", 7, False),
    (["last weekend of November"], "2026-11-28", 2, False),
    (["20 Nov for 4 days", "actually make it till 25 Nov"], "2026-11-20", 6, False),
    (["sometime in November for 4 days"], None, 4, False),  # vague: start date must be asked
    (["15 Dec for 3 days"], "2026-12-15", 3, True),  # outside flight data
    (["28 Nov for 5 days"], "2026-11-28", 5, True),  # would end 2 Dec
    (["tomorrow for 3 days"], TOMORROW, 3, True),  # October: outside flight data
]


def main() -> None:
    """Run every phrasing through extraction and the date check."""
    passed = 0
    for turns, exp_start, exp_days, exp_problem in CASES:
        state: TripState = dict(BASE)
        for message in turns:
            state["user_message"] = message
            state.update(extract_fields(state))
        state.update(check_missing(state))

        problem = state.get("date_problem")
        ok = (state.get("start_date") == exp_start and state.get("num_days") == exp_days
              and bool(problem) == exp_problem)
        passed += ok
        print(f"\n{'PASS' if ok else 'FAIL'}  {' -> '.join(turns)}")
        print(f"      got start={state.get('start_date')} days={state.get('num_days')} "
              f"missing={state['missing_fields']}")
        if not ok:
            print(f"      expected start={exp_start} days={exp_days} problem={exp_problem}")
        if problem:
            question = ask_clarifying(state)["clarifying_question"]
            print(f"      Agent: {question}")

    print(f"\n{passed}/{len(CASES)} date cases passed")


if __name__ == "__main__":
    main()
