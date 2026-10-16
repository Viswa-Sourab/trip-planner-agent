"""Streamlit chat UI for the trip-planner agent. Run: streamlit run app.py

Wraps the same chat_turn() as the terminal chat (src/main.py), so the agent behaves identically.
TripState lives in st.session_state, so follow-ups ("make it cheaper") work across messages.
"""

import sys
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import streamlit as st  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from main import chat_turn, new_session  # noqa: E402
from plan_render import inr  # noqa: E402
from rag import INDEX_DIR, build_index  # noqa: E402
from state import TripState  # noqa: E402

EXAMPLES = [
    "Plan a trip to Singapore from Delhi, 10 Nov for 4 days, 2 people, budget 100000",
    "Plan a trip to Goa from Hyderabad, 12 to 15 Nov, 2 people",
    "Do Indian citizens need a visa for Bangkok?",
]
TRIP_FIELDS = [("destination", "Destination"), ("origin", "From"), ("start_date", "Start date"),
               ("num_days", "Days"), ("travellers", "Travellers"), ("budget", "Budget (INR)"),
               ("preferences", "Preferences")]


def start_new_trip() -> None:
    """Forget the trip and the chat; a new trip is also a new LangSmith thread."""
    st.session_state.trip = {}
    st.session_state.session = new_session()
    st.session_state.messages = []


def sources_used(state: TripState, made_plan: bool) -> list[dict]:
    """Retrieved document chunks behind this turn's plan facts or travel answer."""
    if made_plan:
        return state.get("facts_context") or []
    if state.get("answer"):
        return state.get("answer_context") or []
    return []


def show_costs(costs: dict) -> None:
    """Total cost, budget and the difference, as metric cards."""
    total, budget = costs["total"], costs["budget"]
    cols = st.columns(3)
    cols[0].metric("Total cost", inr(total))
    cols[1].metric("Budget", inr(budget) if budget else "not given")
    if total is not None and budget:
        diff = budget - total
        label = "Within budget by" if diff >= 0 else "Over budget by"
        cols[2].metric(label, inr(abs(diff)), delta="within budget" if diff >= 0 else "over budget",
                       delta_color="normal" if diff >= 0 else "inverse")


def show_sources(sources: list[dict]) -> None:
    """Collapsible list of the documents used, with the retrieved text."""
    with st.expander(f"Sources used ({len({s['source'] for s in sources})} documents)"):
        for chunk in sources:
            st.markdown(f"**{chunk['source']}**")
            st.text(chunk["text"])


def show_message(message: dict) -> None:
    """One chat bubble, plus cost cards and sources for agent replies that have them."""
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("costs"):
            show_costs(message["costs"])
        if message.get("bookings") and len(message["bookings"]) > 1:
            st.caption("Booking attempts: " + " → ".join(message["bookings"]))
        if message.get("sources"):
            show_sources(message["sources"])


def run_turn(text: str) -> dict:
    """Send one message through the agent, showing progress while it works."""
    state = st.session_state.trip
    with st.status("Thinking...", expanded=False) as status:
        try:
            result = chat_turn(state, text, on_progress=lambda m: status.update(label=m),
                               session=st.session_state.session)
        except Exception as exc:  # network/API errors shouldn't lose the trip
            status.update(label="Something went wrong", state="error")
            return {"role": "assistant", "content": f"Sorry, something went wrong ({type(exc).__name__}). "
                                                    "Your trip details are kept, please try again."}
        status.update(label="Done", state="complete")
    made_plan = "itinerary" in result["path"]
    costs = {"total": state.get("total_cost"), "budget": state.get("budget")} if made_plan else None
    return {"role": "assistant", "content": result["reply"], "costs": costs,
            "bookings": result["bookings"], "sources": sources_used(state, made_plan)}


def sidebar() -> Optional[str]:
    """Trip details so far, a new-trip button and example messages. Returns a clicked example."""
    with st.sidebar:
        st.header("Your trip")
        trip = st.session_state.trip
        known = [(label, trip.get(key)) for key, label in TRIP_FIELDS if trip.get(key)]
        for label, value in known:
            st.markdown(f"**{label}:** {value:,}" if isinstance(value, int) else f"**{label}:** {value}")
        if not known:
            st.caption("Nothing yet. Tell me where you'd like to go.")
        st.button("New trip", on_click=start_new_trip, use_container_width=True)

        st.header("Try")
        clicked = None
        for example in EXAMPLES:
            if st.button(example, use_container_width=True):
                clicked = example
        st.caption("Refine a plan with: \"make it cheaper\", \"go luxury\", \"make it 3 people\".")
        st.caption("Destinations: Singapore, Goa, Bangkok, Mumbai. Flights: November 2026. "
                   "Flight and hotel data is sample data.")
    return clicked


def main() -> None:
    st.set_page_config(page_title="Trip Planner", page_icon="✈️", layout="wide")
    if "trip" not in st.session_state:
        start_new_trip()
    if not (INDEX_DIR / "index.faiss").exists():
        with st.spinner("Building the document index (first run only)..."):
            build_index()

    st.title("✈️ Trip Planner")
    st.caption("Plans trips with flights, hotel, weather and a day-by-day itinerary within your budget.")
    clicked = sidebar()

    for message in st.session_state.messages:
        show_message(message)

    text = st.chat_input("Describe your trip, or ask a travel question") or clicked
    if text:
        user_message = {"role": "user", "content": text}
        st.session_state.messages.append(user_message)
        show_message(user_message)
        with st.chat_message("assistant"):
            reply = run_turn(text)
        st.session_state.messages.append(reply)
        st.rerun()  # redraw from history, so the sidebar shows the updated trip details


if __name__ == "__main__":
    main()
