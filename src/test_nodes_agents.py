"""Phase 7 check: run the agent nodes in order on hard-coded states. Run: python src/test_nodes_agents.py"""

import use_test_project  # noqa: F401  (must be first: traces go to the test project)

from nodes_agents import advisory_node, booking_agent, destination_agent, itinerary_agent, refuse_node
from rag import INDEX_DIR, build_index
from state import TripState

TRIP: TripState = {
    "destination": "Singapore", "origin": "Hyderabad", "start_date": "2026-11-10",
    "num_days": 4, "travellers": 2, "budget": 80000, "retry_count": 0,
}


def print_booking(state: TripState) -> None:
    """Print chosen items and the Python-computed costs so they can be checked by hand."""
    print(f"Tier: {state['tier']}")
    for f in state["flights"]:
        print(f"  Flight {f['id']}: {f['origin']} -> {f['destination']} {f['date']} "
              f"{f['airline']} ({f['tier']}) INR {f['price_inr']:,}")
    for h in state["hotels"]:
        print(f"  Hotel  {h['id']}: {h['name']} ({h['tier']}) INR {h['price_per_night_inr']:,}/night")
    for k, v in state["cost_breakdown"].items():
        print(f"    {k:<34} {v}")
    print(f"  TOTAL: {state['total_cost']}")
    print(f"  Weather source: {state['weather'].get('source', state['weather'])}")
    print(f"  Notes: {state['booking_notes'] or 'none'}")


def main() -> None:
    """Full run (standard tier), a budget-tier retry, and a blocked destination."""
    if not (INDEX_DIR / "index.faiss").exists():
        build_index()

    print("=== 1. Full run: Hyderabad -> Singapore, 10 Nov, 4 days, 2 people, budget 80,000 ===")
    state = dict(TRIP)
    for node in (advisory_node, destination_agent, booking_agent):
        state.update(node(state))
    print(f"Advisory: {state['advisory']}")
    print(f"\nDestination facts:\n{state['destination_facts']}\n")
    print_booking(state)
    state.update(itinerary_agent(state))
    print(f"\n--- Final plan ---\n{state['final_plan']}")

    print("\n=== 2. Same trip, retry_count=1 (should switch to budget tier) ===")
    print_booking({**state, **booking_agent({**state, "retry_count": 1})})

    print("\n=== 3. Blocked destination: Dubai ===")
    blocked = {**TRIP, "destination": "Dubai"}
    blocked.update(advisory_node(blocked))
    if blocked["advisory_blocked"]:
        blocked.update(refuse_node(blocked))
    print(f"advisory_blocked={blocked['advisory_blocked']}\n{blocked.get('final_plan')}")


if __name__ == "__main__":
    main()
