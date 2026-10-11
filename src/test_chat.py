"""Phase 9 check: the multi-turn checkpoint conversation, through the same chat_turn() as main.py.

Run: python src/test_chat.py   (3 itinerary calls, about 10 cents)
"""

import use_test_project  # noqa: F401  (must be first: traces go to the test project)

from main import chat_turn, new_session
from rag import INDEX_DIR, build_index
from state import TripState

TRIP_KEYS = ["destination", "origin", "start_date", "num_days", "travellers", "budget"]


def summary(reply: str, path: list[str]) -> str:
    """Plans are long: show only their budget lines. Other replies are shown in full."""
    if "itinerary" not in path:
        return reply
    return "\n  ".join(ln for ln in reply.splitlines() if "budget" in ln.lower() or "already" in ln.lower())


def main() -> None:
    """Run the conversation and check each turn's behaviour."""
    if not (INDEX_DIR / "index.faiss").exists():
        build_index()

    state: TripState = {}
    session = new_session()
    checks: list[tuple[str, bool]] = []

    def turn(message: str) -> dict:
        result = chat_turn(state, message, session=session)
        print(f"\nYou:   {message}\nPath:  {' -> '.join(result['path'])}")
        if result["bookings"]:
            print(f"Cost:  {' | '.join(result['bookings'])}")
        print(f"Agent: {summary(result['reply'], result['path'])}")
        return result

    r = turn("Plan me a trip to Singapore under 50000")
    checks.append(("1. asks for missing details", r["path"][-1] == "ask_user"))

    r = turn("From Hyderabad, starting 10 Nov, 4 days, 2 people")
    checks.append(("2. plan produced", r["path"][-1] == "itinerary"))
    checks.append(("2. budget stated in plan", "budget" in r["reply"].lower()))
    trip = {k: state.get(k) for k in TRIP_KEYS}
    facts = state.get("destination_facts")

    r = turn("Make it cheaper")
    checks.append(("3. re-plans without asking again", "ask_user" not in r["path"] and r["path"][-1] == "itinerary"))
    checks.append(("3. trip details kept", all(state.get(k) == v for k, v in trip.items())))
    checks.append(("3. starts on budget tier", r["bookings"][:1] == ["budget = INR 91,166"]
                   or r["bookings"][0].startswith("budget")))
    checks.append(("3. says it's already the cheapest", "cheapest option" in r["reply"].lower()))
    checks.append(("3. destination facts reused", state.get("destination_facts") == facts))

    r = turn("Do I need a visa?")
    checks.append(("4. travel question answered", r["path"] == ["guard", "answer_question"]
                   and "singapore_visa.md" in r["reply"]))

    r = turn("what is 2+3")
    checks.append(("5. off-topic refused", r["path"] == ["guard"]))
    checks.append(("5. trip still kept after refusal", all(state.get(k) == v for k, v in trip.items())))

    r = turn("Actually, go luxury")
    tiers = [b.split(" =")[0] for b in r["bookings"]]
    checks.append(("6. premium first, then capped retries", tiers == ["premium", "standard", "budget"]))

    print("\n=== Checks ===")
    for name, ok in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    print(f"\n{sum(ok for _, ok in checks)}/{len(checks)} checks passed")


if __name__ == "__main__":
    main()
