"""Phase 4 check: retrieval returns chunks from the right files. Run: python src/test_rag.py"""

import use_test_project  # noqa: F401  (must be first: traces go to the test project)

from rag import INDEX_DIR, build_index, retrieve

# (question, city filter, doc_type filter)
QUESTIONS: list[tuple[str, str | None, str | None]] = [
    ("Do Indian citizens need a visa to visit Singapore?", None, None),  # visa-specific, unfiltered
    ("What are the best beaches to visit in Goa?", None, None),
    ("Is it safe to travel to Dubai right now?", None, None),
    ("How do I get around the city by public transport?", "bangkok", None),
    ("What is the weather like during the monsoon?", "mumbai", "guide"),
]


def main() -> None:
    """Build the index if needed, then print the source of every retrieved chunk."""
    if not (INDEX_DIR / "index.faiss").exists():
        print("No index found, building it...")
        build_index()

    for question, city, doc_type in QUESTIONS:
        filters = ", ".join(f"{n}={v}" for n, v in [("city", city), ("doc_type", doc_type)] if v)
        print(f"\nQ: {question}" + (f"  [{filters}]" if filters else ""))
        for chunk in retrieve(question, city=city, doc_type=doc_type):
            m = chunk.metadata
            print(f"  - {m['source']:<24} city={m['city']:<10} doc_type={m['doc_type']}")


if __name__ == "__main__":
    main()
