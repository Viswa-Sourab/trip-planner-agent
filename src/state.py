"""Shared LangGraph state carried through one trip-planning run."""

from typing import Optional, TypedDict


class TripState(TypedDict, total=False):
    """Everything the nodes read and write. total=False: nodes return only what they change."""

    # Latest user input
    user_message: str

    # Trip request (filled by extraction, kept across turns)
    destination: Optional[str]
    origin: Optional[str]
    start_date: Optional[str]  # YYYY-MM-DD, required
    num_days: Optional[int]  # required; inclusive: 10 Nov to 14 Nov = 5 days
    travellers: Optional[int]
    budget: Optional[int]  # INR
    preferences: Optional[str]
    tier_preference: Optional[str]  # budget | standard | premium ("make it cheaper", "go luxury")

    # Guardrails
    scope: str  # trip_request | trip_followup | off_topic | injection | error
    guardrail_reply: Optional[str]  # fixed reply when the message is blocked

    # Flight availability (nodes_flights.py)
    flight_message: Optional[str]  # set when planning stops: no route, unserved city, date suggestion, thanks
    date_offer: Optional[dict]  # pending suggestion {"start_date", "num_days"}; kept until the next reply
    offer_answer: Optional[str]  # "yes" | "no" to the pending suggestion

    # Control flow
    missing_fields: list[str]
    date_problem: Optional[str]  # why the dates can't be booked (past / outside flight data)
    clarifying_question: Optional[str]
    advisory_blocked: bool
    retry_count: int  # budget retries used so far (capped in graph.py)
    over_budget: bool  # set by budget_check
    retry_booking: bool  # budget_check's decision: loop back to booking?

    # Results
    advisory: dict  # output of check_advisory
    destination_facts: str
    facts_city: str  # city destination_facts belong to, so they can be reused across turns
    facts_context: list[dict]  # retrieved chunks behind destination_facts ({"source", "text"})
    answer_context: list[dict]  # retrieved chunks behind a travel-question answer
    tier: str  # tier the booking agent searched for this attempt
    flights: list[dict]  # chosen [outbound, return]
    hotels: list[dict]  # chosen hotel (empty if none / 1-day trip)
    weather: dict
    cost_breakdown: dict  # itemised costs, computed in Python
    total_cost: Optional[float]  # None when flights or hotel are unavailable
    booking_notes: list[str]  # fallbacks and unavailable items, shown to the user
    final_plan: str  # itinerary, or the refusal message when blocked
    answer: str  # reply to a travel question (no trip planned)
