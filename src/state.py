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

    # Control flow
    missing_fields: list[str]
    clarifying_question: Optional[str]
    advisory_blocked: bool
    retry_count: int

    # Results
    advisory: dict  # output of check_advisory
    destination_facts: str
    tier: str  # tier the booking agent searched for this attempt
    flights: list[dict]  # chosen [outbound, return]
    hotels: list[dict]  # chosen hotel (empty if none / 1-day trip)
    weather: dict
    cost_breakdown: dict  # itemised costs, computed in Python
    total_cost: Optional[float]  # None when flights or hotel are unavailable
    booking_notes: list[str]  # fallbacks and unavailable items, shown to the user
    final_plan: str  # itinerary, or the refusal message when blocked
