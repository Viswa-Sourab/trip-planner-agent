"""Travel-question node: answers destination questions from documents without planning a trip."""

from answer_from_docs import NOT_FOUND, answer
from rag import DOCS_DIR
from state import TripState

# Cities we have documents for, from filenames like singapore_visa.md.
KNOWN_CITIES = sorted({p.stem.split("_")[0] for p in DOCS_DIR.glob("*.md")})

VISA_NOTE = "Please verify visa rules with the official source before travel."


def _question_city(question: str, state: TripState) -> str | None:
    """City to filter retrieval by: the one named in the question, else the trip in progress."""
    text = question.lower()
    named = [c for c in KNOWN_CITIES if c in text]
    if len(named) == 1:
        return named[0]
    if named:  # several cities named (e.g. a comparison): search all documents
        return None
    destination = (state.get("destination") or "").lower()
    return destination if destination in KNOWN_CITIES else None


def answer_question(state: TripState) -> dict:
    """Answer a travel question only from the documents, with sources. Trip details are untouched."""
    question = state.get("user_message", "")
    result = answer(question, city=_question_city(question, state))
    text = result["answer"].strip()
    if NOT_FOUND in text:
        return {"answer": text, "answer_context": result["context"]}

    if "visa" in question.lower() or any(s.endswith("_visa.md") for s in result["sources"]):
        text += f"\n\n{VISA_NOTE}"
    return {"answer": f"{text}\n\nSources: {', '.join(result['sources'])}",
            "answer_context": result["context"]}
