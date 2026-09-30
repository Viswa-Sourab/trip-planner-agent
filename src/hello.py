"""Phase 2: hello-world LLM call to verify the OpenAI key and LangSmith tracing."""

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()

llm = ChatOpenAI(model="gpt-5.4-mini", temperature=0)
print(llm.invoke("Say hello in one short sentence.").content)
