"""Phase 6 check: run the 5 checkpoint conversations. Run: python src/test_nodes_input.py"""

import use_test_project  # noqa: F401  (must be first: traces go to the test project)

from nodes_input import TRIP_FIELDS, ask_clarifying, check_missing, extract_fields
from state import TripState

# (name, user turns, expected missing fields after the last turn, expected field values)
CASES: list[tuple[str, list[str], set[str], dict]] = [
    ("Budget-driven, incomplete", ["Plan me a trip to Singapore under 50000"],
     {"origin", "travellers", "start_date", "num_days"}, {"destination": "Singapore", "budget": 50000}),
    ("Nothing given", ["Plan a trip"],
     {"destination", "origin", "travellers", "start_date", "num_days"}, {}),
    ("Days but no start date", ["Vijayawada to Goa, 4 days, 2 people"],
     {"start_date"}, {"origin": "Vijayawada", "destination": "Goa", "num_days": 4, "travellers": 2}),
    ("Start date but no length", ["Delhi to Goa from 12 Nov, 2 people"],
     {"num_days"}, {"origin": "Delhi", "destination": "Goa", "start_date": "2026-11-12", "travellers": 2}),
    ("Complete, date range", ["Mumbai from 10 Nov to 14 Nov, from Hyderabad, just me"],
     set(), {"destination": "Mumbai", "origin": "Hyderabad", "start_date": "2026-11-10",
             "num_days": 5, "travellers": 1}),
    ("Multi-turn", ["Singapore trip", "from Delhi, 5 days, 2 of us", "starting 12 November"],
     set(), {"destination": "Singapore", "origin": "Delhi", "start_date": "2026-11-12",
             "num_days": 5, "travellers": 2}),
]


def run_turn(state: TripState, message: str) -> TripState:
    """One turn: extract -> check_missing -> (ask if anything is missing)."""
    state["user_message"] = message
    state.pop("clarifying_question", None)
    state.update(extract_fields(state))
    state.update(check_missing(state))
    if state["missing_fields"]:
        state.update(ask_clarifying(state))
    return state


def main() -> None:
    """Run every case and print PASS/FAIL against the expectations."""
    passed = 0
    for name, turns, expected_missing, expected_fields in CASES:
        print(f"\n=== {name} ===")
        state: TripState = {}
        for message in turns:
            state = run_turn(state, message)
            fields = {f: state[f] for f in TRIP_FIELDS if state.get(f) is not None}
            print(f"You:       {message}")
            print(f"Extracted: {fields}")
            print(f"Missing:   {state['missing_fields']}")
            if state.get("clarifying_question"):
                print(f"Agent:     {state['clarifying_question']}")

        problems = []
        if set(state["missing_fields"]) != expected_missing:
            problems.append(f"missing should be {sorted(expected_missing)}")
        for field, value in expected_fields.items():
            actual = state.get(field)
            same = actual.lower() == value.lower() if isinstance(value, str) and actual else actual == value
            if not same:
                problems.append(f"{field} should be {value!r}, got {actual!r}")
        ok = not problems
        passed += ok
        print("Result:   ", "PASS" if ok else "FAIL: " + "; ".join(problems))

    print(f"\n{passed}/{len(CASES)} cases passed")


if __name__ == "__main__":
    main()
