"""Phase 8 check: run the graph on 5 inputs and verify the path each one takes.

Run: python src/test_graph.py
"""

import use_test_project  # noqa: F401  (must be first: traces go to the test project)

from graph import app
from rag import INDEX_DIR, build_index
from state import TripState

FULL = ["guard", "extract", "check_missing", "advisory", "flight_check", "destination", "booking",
        "budget_check"]

# (name, message, expected node path)
CASES: list[tuple[str, str, list[str]]] = [
    ("Off-topic", "what is 2 +3",
     ["guard"]),
    ("Travel question", "Do Indian citizens need a visa for Bangkok?",
     ["guard", "answer_question"]),
    ("Incomplete", "Plan a trip",
     ["guard", "extract", "check_missing", "ask_user"]),
    ("Generous budget", "Hyderabad to Goa from 12 Nov to 15 Nov, 2 people, budget 100000",
     FULL + ["itinerary"]),
    ("Budget too low", "Hyderabad to Singapore from 10 Nov for 4 days, 2 people, budget 80000",
     FULL + ["booking", "budget_check", "itinerary"]),
    ("Advisory-blocked", "Mumbai to Dubai from 14 Nov for 3 days, just me",
     ["guard", "extract", "check_missing", "advisory", "refuse"]),
    ("Retry succeeds", "Hyderabad to Singapore from 10 Nov for 4 days, 2 people, budget 100000",
     FULL + ["booking", "budget_check", "itinerary"]),
]


def run_case(message: str) -> tuple[list[str], TripState, list[str]]:
    """Stream the graph, returning the node path, final state and per-booking summaries."""
    state: TripState = {"user_message": message, "retry_count": 0}
    path, bookings = [], []
    for step in app.stream(state, stream_mode="updates"):
        for node, update in step.items():
            path.append(node)
            state.update(update or {})
            if node == "booking":
                bookings.append(f"{update['tier']}: INR {update['total_cost']:,.0f}"
                                if update.get("total_cost") is not None else f"{update['tier']}: unavailable")
    return path, state, bookings


def main() -> None:
    """Run every case and print PASS/FAIL on the path taken."""
    if not (INDEX_DIR / "index.faiss").exists():
        build_index()

    passed = 0
    for name, message, expected in CASES:
        path, state, bookings = run_case(message)
        ok = path == expected
        passed += ok
        print(f"\n=== {name} ===\nYou:      {message}")
        print(f"Path:     {' -> '.join(path)}")
        if bookings:
            print(f"Bookings: {' | '.join(bookings)}  (budget INR {state.get('budget') or 0:,})")
            print(f"Retries:  {state.get('retry_count')}   over_budget: {state.get('over_budget')}")
        if state.get("guardrail_reply"):
            print(f"Agent:    {state['guardrail_reply']}  [guard: {state.get('scope')}]")
        elif state.get("answer"):
            print(f"Agent:    {state['answer']}")
        elif state.get("clarifying_question"):
            print(f"Agent:    {state['clarifying_question']}")
        elif "itinerary" in path:
            lines = [ln for ln in state["final_plan"].splitlines() if "budget" in ln.lower()]
            print("Plan budget lines:\n  " + "\n  ".join(lines or ["(none found)"]))
        else:
            print(f"Agent:    {state.get('final_plan')}")
        print("Result:  ", "PASS" if ok else f"FAIL: expected {' -> '.join(expected)}")

    print(f"\n{passed}/{len(CASES)} paths correct")


if __name__ == "__main__":
    main()
