"""Travel questions are answered from documents, not turned into trip planning.

Run: python src/test_questions.py   (no itinerary calls)
"""

import use_test_project  # noqa: F401  (must be first: traces go to the test project)

from answer_from_docs import NOT_FOUND
from graph import app
from guardrails import guard_node
from state import TripState

MID_TRIP: TripState = {"destination": "Singapore", "origin": "Delhi", "travellers": 2}

# (message, prior trip state, source file the answer must cite, or NOT_FOUND)
CASES: list[tuple[str, TripState, str]] = [
    ("Do Indian citizens need a visa for Bangkok?", {}, "bangkok_visa.md"),
    ("What is the best time to visit Goa?", {}, "goa_guide.md"),
    ("Is Singapore safe for tourists right now?", {}, "singapore_"),
    ("How do I get around in Mumbai?", {}, "mumbai_guide.md"),
    ("Do Indian citizens need a visa for Tokyo?", {}, NOT_FOUND),
    ("Do I need a visa?", MID_TRIP, "singapore_visa.md"),  # city comes from the trip in progress
]


def main() -> None:
    """Check each question takes the answer path, cites the right file, and keeps trip details."""
    passed = 0
    for message, prior, expected in CASES:
        state: TripState = {**prior, "user_message": message}
        path = []
        for step in app.stream(state, stream_mode="updates"):
            for node, update in step.items():
                path.append(node)
                state.update(update or {})

        answer = state.get("answer") or ""
        trip_kept = all(state.get(k) == v for k, v in prior.items())
        ok = path == ["guard", "answer_question"] and expected in answer and trip_kept
        passed += ok
        print(f"\n{'PASS' if ok else 'FAIL'}  {message}")
        print(f"      path: {' -> '.join(path)}" + ("" if trip_kept else "   (trip details changed!)"))
        print("      " + answer.replace("\n", "\n      "))

    print("\n=== plan + question in one message stays a trip request ===")
    label = guard_node({"user_message": "Plan a 4 day Bangkok trip from Mumbai starting 15 Nov "
                                        "for 2 people, and do we need a visa?"})["scope"]
    ok = label == "trip_request"
    passed += ok
    print(f"{'PASS' if ok else 'FAIL'}  label: {label}")

    print(f"\n{passed}/{len(CASES) + 1} checks passed")


if __name__ == "__main__":
    main()
