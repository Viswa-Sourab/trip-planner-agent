"""Playground for trying natural-language queries on the full agent.

Edit QUERIES below, then run: python3 src/try_agent.py
Note: each query that reaches the itinerary makes one gpt-6.1-sol call (about 3 cents).
"""

from graph import app
from rag import INDEX_DIR, build_index
from state import TripState

# ---------------------------------------------------------------------------
# Write your queries here.
#   - A single string = one message.
#   - A list of strings = a conversation: the agent keeps what you said in earlier
#     turns, so you can answer its clarifying questions.
#
# Destinations: Singapore, Goa, Bangkok, Mumbai (Dubai is advisory-blocked)
# Origins: Vijayawada, Hyderabad, Mumbai, Delhi
# Flights exist for November 2026 only. Budget is in INR.
# ---------------------------------------------------------------------------
QUERIES: list[str | list[str]] = [
    "Plan me a trip from 28th Nov Vijayawada to Singapore for 5 days with a budget of 1,00,000 INR",
    ["what is 2 +3 "],
    "Plan a trip from Hyderabad to Goa for 4 days in November 2026 for 2 people with a budget of 50k INR",
]

SHOW_FULL_PLAN = True  # False = only show the path, costs and budget status

# Per-trip fields cleared before each turn so old results never leak into a new answer.
PER_TURN_FIELDS = ["scope", "guardrail_reply", "answer", "date_problem",
                   "clarifying_question", "final_plan", "missing_fields", "advisory", "advisory_blocked",
                   "destination_facts", "tier", "flights", "hotels", "weather", "cost_breakdown",
                   "total_cost", "booking_notes", "over_budget", "retry_booking"]


def run_turn(state: TripState, message: str) -> TripState:
    """Send one message through the graph, keeping trip details from earlier turns."""
    for field in PER_TURN_FIELDS:
        state.pop(field, None)
    state.update({"user_message": message, "retry_count": 0})

    path, tiers = [], []
    for step in app.stream(state, stream_mode="updates"):
        for node, update in step.items():
            path.append(node)
            state.update(update or {})
            if node == "booking":
                total = update.get("total_cost")
                tiers.append(f"{update['tier']} = " + (f"INR {total:,.0f}" if total is not None else "unavailable"))

    print(f"\nYou:   {message}")
    print(f"Path:  {' -> '.join(path)}")
    if tiers:
        budget = f"INR {state['budget']:,}" if state.get("budget") else "none"
        print(f"Cost:  {' | '.join(tiers)}   (budget: {budget}, retries: {state.get('retry_count', 0)})")
    if state.get("guardrail_reply"):
        print(f"Agent: {state['guardrail_reply']}   [blocked by guardrail: {state.get('scope')}]")
    elif state.get("answer"):
        print(f"Agent: {state['answer']}")
    elif state.get("clarifying_question"):
        print(f"Agent: {state['clarifying_question']}")
    elif SHOW_FULL_PLAN or "itinerary" not in path:
        print(f"Agent:\n{state.get('final_plan')}")
    else:
        lines = [ln for ln in state.get("final_plan", "").splitlines() if "budget" in ln.lower()]
        print("Agent (budget lines only):\n  " + "\n  ".join(lines))
    return state


def main() -> None:
    """Run every query or conversation in QUERIES."""
    if not (INDEX_DIR / "index.faiss").exists():
        build_index()

    for query in QUERIES:
        turns = [query] if isinstance(query, str) else query
        print("=" * 80)
        state: TripState = {}
        for message in turns:
            try:
                state = run_turn(state, message)
            except Exception as exc:  # keep going so one bad query doesn't stop the rest
                print(f"\nYou:   {message}\nERROR: {type(exc).__name__}: {exc}")
                break


if __name__ == "__main__":
    main()
