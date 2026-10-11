"""Playground for trying natural-language queries on the full agent.

Edit QUERIES below, then run: python3 src/try_agent.py
Note: each query that reaches the itinerary makes one gpt-6.1-sol call (about 3 cents).
"""

from main import chat_turn, new_session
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


def run_turn(state: TripState, message: str, session: dict | None = None) -> TripState:
    """Send one message through the graph (same logic as the chat), printing extra detail."""
    result = chat_turn(state, message, session=session)
    path = result["path"]

    print(f"\nYou:   {message}")
    print(f"Path:  {' -> '.join(path)}")
    if result["bookings"]:
        budget = f"INR {state['budget']:,}" if state.get("budget") else "none"
        print(f"Cost:  {' | '.join(result['bookings'])}   "
              f"(budget: {budget}, retries: {state.get('retry_count', 0)})")
    if state.get("guardrail_reply"):
        print(f"Agent: {result['reply']}   [blocked by guardrail: {state.get('scope')}]")
    elif "itinerary" in path and not SHOW_FULL_PLAN:
        lines = [ln for ln in result["reply"].splitlines() if "budget" in ln.lower()]
        print("Agent (budget lines only):\n  " + "\n  ".join(lines))
    else:
        print(f"Agent: {result['reply']}")
    return state


def main() -> None:
    """Run every query or conversation in QUERIES."""
    if not (INDEX_DIR / "index.faiss").exists():
        build_index()

    for query in QUERIES:
        turns = [query] if isinstance(query, str) else query
        print("=" * 80)
        state: TripState = {}
        session = new_session()  # one LangSmith thread per conversation
        for message in turns:
            try:
                state = run_turn(state, message, session)
            except Exception as exc:  # keep going so one bad query doesn't stop the rest
                print(f"\nYou:   {message}\nERROR: {type(exc).__name__}: {exc}")
                break


if __name__ == "__main__":
    main()
