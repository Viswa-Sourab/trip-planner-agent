"""Playground for trying tool queries. Edit QUERIES below, then run: python3 src/try_tools.py"""

from pprint import pprint

from tools import check_advisory, get_weather, search_flights, search_hotels

# ---------------------------------------------------------------------------
# Write your queries here, one per line, inside quotes. Add or remove freely.
#
#   search_flights(origin, destination, "YYYY-MM-DD", max_price=None, tier=None)
#   search_hotels(city, nights, max_price_per_night=None, tier=None)
#   get_weather(city, "YYYY-MM-DD", "YYYY-MM-DD")
#   check_advisory(city)
#
# Origins: Vijayawada, Hyderabad, Mumbai, Delhi
# Cities:  Singapore, Goa, Dubai, Bangkok, Mumbai
# Flight dates: 2026-11-01 to 2026-11-30 (both directions)   Tiers: budget, standard, premium
# ---------------------------------------------------------------------------
QUERIES = [
    'search_flights("Hyderabad", "Goa", "2026-11-12")',
    'search_flights("Mumbai", "Dubai", "2026-11-14", tier="budget")',
    'search_hotels("Bangkok", 2, tier="premium")',
    'search_hotels("Singapore", 3, max_price_per_night=8000)',
    'get_weather("Dubai", "2026-11-10", "2026-11-12")',
    'check_advisory("Bangkok")',
]

TOOLS = {f.__name__: f for f in (search_flights, search_hotels, get_weather, check_advisory)}


def run(query: str) -> None:
    """Run one query string and print its result."""
    print("=" * 70)
    print(">>>", query)
    try:
        result = eval(query, {"__builtins__": {}}, TOOLS)  # only the four tools are callable
    except Exception as exc:  # show typos etc. without stopping the other queries
        print(f"  ERROR: {type(exc).__name__}: {exc}")
        return
    if isinstance(result, list):
        print(f"  {len(result)} result(s)")
    pprint(result, sort_dicts=False, width=110)


if __name__ == "__main__":
    for q in QUERIES:
        run(q)
