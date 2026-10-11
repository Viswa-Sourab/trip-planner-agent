"""Phase 5 check: run every tool with normal and empty/bad input. Run: python src/test_tools.py"""

import use_test_project  # noqa: F401  (must be first: traces go to the test project)

from datetime import date, timedelta
from typing import Any, Callable

from tools import check_advisory, get_weather, search_flights, search_hotels


def show(label: str, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
    """Call a tool and print a compact view of its result."""
    result = fn(*args, **kwargs)
    print(f"\n{label}")
    if isinstance(result, list):
        print(f"  -> {len(result)} result(s)")
        for r in result[:3]:
            print("    ", {k: v for k, v in r.items() if k != "id"})
    elif isinstance(result, dict) and "days" in result:
        print(f"  -> source: {result['source']}")
        for d in result["days"][:3]:
            print("    ", d)
    else:
        print("  ->", result)


def main() -> None:
    """Exercise each tool with normal input, then with input that should come back empty."""
    print("=== search_flights ===")
    show("Hyderabad -> Singapore, 2026-11-10", search_flights, "Hyderabad", "Singapore", "2026-11-10")
    show("Delhi -> Goa, 2026-11-12, budget tier only", search_flights, "Delhi", "Goa", "2026-11-12", tier="budget")
    show("[empty] Vijayawada -> Bangkok (route with no flights)", search_flights, "Vijayawada", "Bangkok", "2026-11-10")
    show("[empty] Hyderabad -> Singapore, date outside mock range", search_flights, "Hyderabad", "Singapore", "2026-12-25")
    show("[empty] max_price too low", search_flights, "Hyderabad", "Singapore", "2026-11-10", max_price=1000)
    show("[bad input] max_price is a string", search_flights, "Hyderabad", "Singapore", "2026-11-10", max_price="cheap")

    print("\n=== search_hotels ===")
    show("Goa, 3 nights", search_hotels, "Goa", 3)
    show("Goa, 3 nights, standard tier (sold-out Novotel excluded)", search_hotels, "Goa", 3, tier="standard")
    show("[empty] Tokyo (city not in data)", search_hotels, "Tokyo", 3)
    show("[empty] Singapore under 1000/night", search_hotels, "Singapore", 3, max_price_per_night=1000)
    show("[empty] 0 nights", search_hotels, "Goa", 0)

    print("\n=== get_weather ===")
    soon = date.today() + timedelta(days=3)
    show(f"Goa, {soon} to {soon + timedelta(days=2)} (within forecast window)",
         get_weather, "Goa", soon.isoformat(), (soon + timedelta(days=2)).isoformat())
    show("Singapore, 2026-11-10 to 2026-11-14 (beyond forecast -> historical)",
         get_weather, "Singapore", "2026-11-10", "2026-11-14")
    show("[error] Atlantis (unknown city)", get_weather, "Atlantis", "2026-11-10", "2026-11-14")
    show("[error] end date before start date", get_weather, "Goa", "2026-11-14", "2026-11-10")
    show("[error] malformed date", get_weather, "Goa", "next friday", "2026-11-14")

    print("\n=== check_advisory ===")
    for city in ["Goa", "Singapore", "Dubai", "Tokyo", "../../.env"]:
        show(f"{city}", check_advisory, city)


if __name__ == "__main__":
    main()
