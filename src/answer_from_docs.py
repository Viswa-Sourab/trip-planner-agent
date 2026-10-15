"""Answer destination questions strictly from retrieved documents. Run: python src/answer_from_docs.py"""

from typing import Optional

from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from rag import retrieve

NOT_FOUND = "I don't know based on the available documents."

PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You answer travel questions using ONLY the context below. "
     "Do not use outside knowledge, and do not guess or fill gaps. "
     f'If the context does not contain the answer, reply exactly: "{NOT_FOUND}" '
     "Cite the source file in square brackets after each fact, e.g. [singapore_visa.md].\n\n"
     "Context:\n{context}"),
    ("human", "{question}"),
])

chain = PROMPT | ChatOpenAI(model="gpt-5.4-mini", temperature=0) | StrOutputParser()


def _format_context(chunks: list[Document]) -> str:
    """Join chunks into one context string, each labelled with its source file."""
    return "\n\n".join(f"[{c.metadata['source']}]\n{c.page_content}" for c in chunks)


def answer(question: str, city: Optional[str] = None, doc_type: Optional[str] = None) -> dict:
    """Retrieve chunks for the question and answer only from them.

    "context" is the retrieved text itself, kept so answers can be checked for faithfulness.
    """
    chunks = retrieve(question, city=city, doc_type=doc_type)
    text = chain.invoke({"context": _format_context(chunks), "question": question})
    sources = sorted({c.metadata["source"] for c in chunks})
    context = [{"source": c.metadata["source"], "text": c.page_content} for c in chunks]
    return {"answer": text, "sources": sources, "context": context}


if __name__ == "__main__":
    questions = [
        "Do Indian citizens need a visa to visit Singapore?",
        "What is the best time of year to visit Goa?",
        "Do Indian citizens need a visa for Tokyo?",  # not in our documents -> should say it doesn't know
        "What is the name of the head chef at the Taj Mahal Palace?",  # covered city, missing fact
    ]
    for q in questions:
        result = answer(q)
        print(f"\nQ: {q}\nA: {result['answer']}\nRetrieved from: {', '.join(result['sources'])}")
