"""Terminal chat with the trip-planner agent. Run: python3 src/main.py

The trip (destination, dates, travellers, budget...) is remembered for the whole session,
so you can refine a plan ("make it cheaper", "make it 3 people"). Type `new` to start over.
Nothing is saved after the program exits.
"""

import uuid
from typing import Callable, Optional

from langsmith import traceable
from langsmith.run_helpers import get_current_run_tree

from graph import app
from rag import INDEX_DIR, build_index
from state import TripState

# Results of one turn. Cleared before every turn so an old reply is never shown again.
# Trip details (destination, dates, ...), destination_facts/facts_city and a pending
# date_offer are kept: the offer must survive until the user's yes/no on the next turn.
PER_TURN_FIELDS = [
    "scope", "guardrail_reply", "answer", "date_problem", "clarifying_question", "final_plan",
    "flight_message", "offer_answer", "answer_context",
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


def new_session() -> dict:
    """A chat session for LangSmith: one id per conversation, so its turns group into one thread."""
    return {"id": str(uuid.uuid4()), "turn": 0}


def _route_tags(path: list[str]) -> list[str]:
    """Tags describing what a turn did, so runs can be filtered in LangSmith (e.g. 'retry')."""
    tags = []
    if path == ["guard"]:
        tags.append("blocked")
    for node, tag in [("answer_question", "question"), ("offer_reply", "date_offer_reply"),
                      ("ask_user", "ask_user"), ("refuse", "advisory_refused"), ("itinerary", "plan")]:
        if node in path:
            tags.append(tag)
    if path and path[-1] == "flight_check":
        tags.append("no_flights")
    if path.count("booking") > 1:
        tags.append("retry")
    return tags


def chat_turn(
    state: TripState,
    message: str,
    on_progress: Optional[Callable[[str], None]] = None,
    session: Optional[dict] = None,
) -> dict:
    """Run one user message through the graph, updating `state` in place.

    Each turn is one LangSmith run named "trip-planner: turn N", with the session id in its
    metadata (LangSmith's Threads view groups a conversation by it) and tags for the route taken.
    Returns {"reply", "path", "bookings", "booking_attempts"}: "bookings" are display strings,
    "booking_attempts" the same as {"tier", "total"} numbers (used by the evaluators).
    """
    session = session if session is not None else new_session()
    session["turn"] += 1
    return _traced_turn(state, message, on_progress, langsmith_extra={
        "name": f"trip-planner: turn {session['turn']}",
        "metadata": {"session_id": session["id"], "turn": session["turn"]},
    })


@traceable(run_type="chain", process_inputs=lambda inputs: {"message": inputs.get("message")})
def _traced_turn(
    state: TripState, message: str, on_progress: Optional[Callable[[str], None]] = None
) -> dict:
    """The turn itself; wrapped so the graph run nests under one named parent run."""
    for field in PER_TURN_FIELDS:
        state.pop(field, None)
    state.update({"user_message": message, "retry_count": 0})

    path, bookings, attempts = [], [], []
    for step in app.stream(state, stream_mode="updates"):
        for node, update in step.items():
            update = update or {}
            path.append(node)
            state.update(update)
            if node == "booking":
                total = update.get("total_cost")
                attempts.append({"tier": update["tier"], "total": total})
                bookings.append(f"{update['tier']} = " + (f"INR {total:,.0f}" if total is not None
                                                           else "unavailable"))
            message_for_user = _progress_message(node, update)
            if on_progress and message_for_user:
                on_progress(message_for_user)

    run = get_current_run_tree()
    if run:
        run.add_tags(_route_tags(path))
    return {"reply": reply_for(state), "path": path, "bookings": bookings, "booking_attempts": attempts}


def main() -> None:
    """Read messages until the user quits, keeping the trip between turns."""
    if not (INDEX_DIR / "index.faiss").exists():
        print("Building the document index (first run only)...")
        build_index()

    print("Trip planner. I plan trips to Singapore, Goa, Bangkok and Mumbai (flights: November 2026).")
    print("Type 'help' for examples, 'new' to start a new trip, 'quit' to exit.\n")
    state: TripState = {}
    session = new_session()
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
            state, session = {}, new_session()  # a new trip is a new LangSmith thread
            print("Agent: Okay, starting a new trip. Where would you like to go?\n")
            continue

        try:
            result = chat_turn(state, text, on_progress=lambda m: print(f"  ... {m}"), session=session)
            print(f"\nAgent: {result['reply']}\n")
        except KeyboardInterrupt:
            print("\n(Cancelled. Your trip details are kept.)\n")
        except Exception as exc:  # network/API errors shouldn't end the chat or lose the trip
            print(f"\nAgent: Sorry, something went wrong ({type(exc).__name__}). "
                  "Your trip details are kept, please try again.\n")


if __name__ == "__main__":
    main()
