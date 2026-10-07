"""LangGraph wiring: scope guard, input checks, advisory gate, specialists and the capped budget retry loop."""

from langgraph.graph import END, START, StateGraph

from guardrails import OFFER_LABEL, PLAN_LABELS, QUESTION_LABEL, guard_node
from nodes_flights import flight_check, offer_reply
from nodes_qa import answer_question
from nodes_agents import (CHEAPEST_TIER, advisory_node, booking_agent, destination_agent,
                          itinerary_agent, refuse_node)
from nodes_input import ask_clarifying, check_missing, extract_fields
from state import TripState

MAX_RETRIES = 2  # safety cap on budget retries, so the loop can never run forever


def budget_check(state: TripState) -> dict:
    """Decide whether to retry booking with a cheaper tier. Plain code, no LLM.

    Retries only when over budget, under the cap, and a cheaper tier is still left to try.
    """
    total, budget = state.get("total_cost"), state.get("budget")
    retries = state.get("retry_count", 0)
    over = bool(budget) and total is not None and total > budget
    retry = over and retries < MAX_RETRIES and state.get("tier") != CHEAPEST_TIER
    return {
        "over_budget": over,
        "retry_booking": retry,
        "retry_count": retries + 1 if retry else retries,
    }


def route_after_guard(state: TripState) -> str:
    """Trip requests go to planning, travel questions to the docs, everything else stops."""
    scope = state.get("scope")
    if scope in PLAN_LABELS:
        return "plan"
    if scope == OFFER_LABEL:
        return "offer"
    return "question" if scope == QUESTION_LABEL else "blocked"


def route_after_offer(state: TripState) -> str:
    """'yes' plans with the suggested dates; 'no' ends with a thank-you."""
    return "accepted" if state.get("offer_answer") == "yes" else "declined"


def route_after_flight_check(state: TripState) -> str:
    """Plan only if the requested flights exist; otherwise the flight message is the reply."""
    return "stop" if state.get("flight_message") else "ok"


def route_after_check(state: TripState) -> str:
    """Ask the user if anything required is missing, else continue."""
    return "ask" if state.get("missing_fields") else "go"


def route_after_advisory(state: TripState) -> str:
    """Refuse blocked destinations before any booking work happens."""
    return "blocked" if state.get("advisory_blocked") else "ok"


def route_after_budget(state: TripState) -> str:
    """Loop back to booking if budget_check asked for a retry, else build the itinerary."""
    return "retry" if state.get("retry_booking") else "done"


def build_graph():
    """Build and compile the trip-planner graph."""
    g = StateGraph(TripState)
    g.add_node("guard", guard_node)
    g.add_node("answer_question", answer_question)
    g.add_node("offer_reply", offer_reply)
    g.add_node("flight_check", flight_check)
    g.add_node("extract", extract_fields)
    g.add_node("check_missing", check_missing)
    g.add_node("ask_user", ask_clarifying)
    g.add_node("advisory", advisory_node)
    g.add_node("refuse", refuse_node)
    g.add_node("destination", destination_agent)
    g.add_node("booking", booking_agent)
    g.add_node("budget_check", budget_check)
    g.add_node("itinerary", itinerary_agent)

    g.add_edge(START, "guard")
    g.add_conditional_edges("guard", route_after_guard,
                            {"plan": "extract", "question": "answer_question",
                             "offer": "offer_reply", "blocked": END})
    g.add_edge("answer_question", END)
    g.add_conditional_edges("offer_reply", route_after_offer,
                            {"accepted": "check_missing", "declined": END})
    g.add_edge("extract", "check_missing")
    g.add_conditional_edges("check_missing", route_after_check, {"ask": "ask_user", "go": "advisory"})
    g.add_conditional_edges("advisory", route_after_advisory, {"blocked": "refuse", "ok": "flight_check"})
    g.add_conditional_edges("flight_check", route_after_flight_check, {"ok": "destination", "stop": END})
    g.add_edge("destination", "booking")
    g.add_edge("booking", "budget_check")
    g.add_conditional_edges("budget_check", route_after_budget, {"retry": "booking", "done": "itinerary"})
    g.add_edge("ask_user", END)
    g.add_edge("refuse", END)
    g.add_edge("itinerary", END)
    return g.compile()


app = build_graph()
