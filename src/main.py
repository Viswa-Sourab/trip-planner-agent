"""Terminal chat with the trip-planner agent. Run: python3 src/main.py

The trip (destination, dates, travellers, budget...) is remembered for the whole session,
so you can refine a plan ("make it cheaper", "make it 3 people"). Type `new` to start over.
Nothing is saved after the program exits.
"""

from typing import Callable, Optional

from graph import app
from rag import INDEX_DIR, build_index
from state import TripState

# Results of one turn. Cleared before every turn so an old reply is never shown again.
# Trip details (destination, dates, ...), destination_facts/facts_city and a pending
# date_offer are kept: the offer must survive until the user's yes/no on the next turn.
PER_TURN_FIELDS = [
    "scope", "guardrail_reply", "answer", "date_problem", "clarifying_question", "final_plan",
    "flight_message", "offer_answer",
    "missing_fields", "advisory", "advisory_blocked", "tier", "flights", "hotels", "weather",
    "cost_breakdown", "total_cost", "booking_notes", "over_budget", "retry_booking",
]

HELP = """Tell me about your trip in your own words, e.g.
  "Plan a trip to Goa from Delhi, 20-22 Nov, 2 people, budget 60000"
You can then refine it: "make it cheaper", "go luxury", "make it 3 people", "change to Bangkok".
You can also ask travel questions: "Do I need a visa for Singapore?"
Commands: new (start a new trip), help, quit"""


def _progress_message(node: str, update: dict) -> Optional[str]:
    """What to tell the user after a node finishes, so long steps don't look frozen."""
    if node == "flight_check" and not update.get("flight_message"):
        return "Flights available. Checking destination info..."
    if node == "destination":
        return "Searching flights, hotels and weather..."
    if node == "budget_check":
        if update.get("retry_booking"):
            return "Over budget, trying cheaper options..."
        return "Writing your itinerary (this can take about 30 seconds)..."
    return None


def reply_for(state: TripState) -> str:
    """Pick this turn's reply: guardrail refusal, travel answer, question, flight message, or plan."""
    for field in ("guardrail_reply", "answer", "clarifying_question", "flight_message", "final_plan"):
        if state.get(field):
            return state[field]
    return "Sorry, I couldn't come up with a reply. Please try rephrasing."


def chat_turn(
    state: TripState, message: str, on_progress: Optional[Callable[[str], None]] = None
) -> dict:
    """Run one user message through the graph, updating `state` in place.

    Returns {"reply", "path", "bookings"} so callers can show as much detail as they like.
    """
    for field in PER_TURN_FIELDS:
        state.pop(field, None)
    state.update({"user_message": message, "retry_count": 0})

    path, bookings = [], []
    for step in app.stream(state, stream_mode="updates"):
        for node, update in step.items():
            update = update or {}
            path.append(node)
            state.update(update)
            if node == "booking":
                total = update.get("total_cost")
                bookings.append(f"{update['tier']} = " + (f"INR {total:,.0f}" if total is not None
                                                           else "unavailable"))
            message_for_user = _progress_message(node, update)
            if on_progress and message_for_user:
                on_progress(message_for_user)
    return {"reply": reply_for(state), "path": path, "bookings": bookings}


def main() -> None:
    """Read messages until the user quits, keeping the trip between turns."""
    if not (INDEX_DIR / "index.faiss").exists():
        print("Building the document index (first run only)...")
        build_index()

    print("Trip planner. I plan trips to Singapore, Goa, Bangkok and Mumbai (flights: November 2026).")
    print("Type 'help' for examples, 'new' to start a new trip, 'quit' to exit.\n")
    state: TripState = {}
    while True:
        try:
            text = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break
        command = text.lower()
        if not text:
            continue
        if command in {"quit", "exit"}:
            print("Goodbye!")
            break
        if command == "help":
            print(f"\n{HELP}\n")
            continue
        if command in {"new", "reset"}:
            state = {}
            print("Agent: Okay, starting a new trip. Where would you like to go?\n")
            continue

        try:
            result = chat_turn(state, text, on_progress=lambda m: print(f"  ... {m}"))
            print(f"\nAgent: {result['reply']}\n")
        except KeyboardInterrupt:
            print("\n(Cancelled. Your trip details are kept.)\n")
        except Exception as exc:  # network/API errors shouldn't end the chat or lose the trip
            print(f"\nAgent: Sorry, something went wrong ({type(exc).__name__}). "
                  "Your trip details are kept, please try again.\n")


if __name__ == "__main__":
    main()
