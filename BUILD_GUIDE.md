# AI Trip Planner Agent: End-to-End Build Guide

A step-by-step runbook for building the agent in VS Code, from an empty folder to a public GitHub repo.
Read `PROJECT_BRIEF.md` first: it defines *what* we are building. This guide is *how*.

---

## How to use this guide

- Work **one phase at a time**. Do not jump ahead.
- Every phase has the same layout: **Goal → Steps → Claude Code prompt → Checkpoint → If it breaks**.
- **Do not move on until the checkpoint passes.** Most beginner pain comes from stacking unfinished steps.
- **Commit to Git after every phase** (`git add . && git commit -m "phase N: ..." && git push`).
- Library versions change quickly. If a code snippet here fails with an import or argument error, check the current docs (LangChain, LangGraph, LangSmith, OpenAI) or paste the error to Claude Code. The snippets show the *shape* of the code, not guaranteed-final syntax.
- Understand what Claude Code writes. Ask it to explain anything unclear. You will be asked about this project in interviews.

### Phase overview

| Phase | What you build | Time (rough) |
|---|---|---|
| 0 | Accounts, keys, spending limit | 30 min |
| 1 | Project setup in VS Code | 45 min |
| 2 | Hello-world LLM call | 20 min |
| 3 | Collect documents and create mock data | 2-3 hours |
| 4 | RAG (Destination knowledge) | 2 hours |
| 5 | Tools (flights, hotels, weather, advisory) | 2 hours |
| 6 | State, field extraction, missing-info check | 2-3 hours |
| 7 | Agent nodes (destination, booking, itinerary) | 2-3 hours |
| 8 | LangGraph wiring and budget retry loop | 2-3 hours |
| 9 | Chat loop (talk to the agent) | 1 hour |
| 10 | LangSmith tracing review | 1 hour |
| 11 | Evaluation dataset and runs | 3 hours |
| 12 | Optional Streamlit UI | 2 hours |
| 13 | README, screenshots, GitHub | 2 hours |

---

## Phase 0: Before you open VS Code

**Goal:** everything you need is ready, and you cannot accidentally run up a bill.

**Steps**
1. **OpenAI:** create an API key at https://platform.openai.com. Add a small credit balance.
2. **Set a spending limit** in the OpenAI billing/limits settings (e.g. a low monthly cap). Do this first.
3. **LangSmith:** sign up at https://smith.langchain.com and create an API key.
4. **GitHub:** have an account ready.
5. **Installed on your computer:** Python 3.10+, VS Code, Git. Confirm in a terminal:
   ```bash
   python --version
   git --version
   ```
   (On some systems the command is `python3`.)
6. **Claude Code:** install it following the official docs at https://docs.claude.com, and confirm it opens inside VS Code.

**Checkpoint:** you have two API keys (OpenAI, LangSmith), a spending cap, and working `python` and `git` commands.

---

## Phase 1: Project setup in VS Code

**Goal:** an empty but correctly structured project with an isolated Python environment.

**Steps**
1. Create a folder `trip-planner-agent`. In VS Code: **File → Open Folder**.
2. Copy `PROJECT_BRIEF.md` and `BUILD_GUIDE.md` into the folder.
3. Open the terminal (**Terminal → New Terminal**) and create a virtual environment:
   ```bash
   python -m venv .venv
   # Windows:      .venv\Scripts\activate
   # macOS/Linux:  source .venv/bin/activate
   ```
   You should see `(.venv)` at the start of the terminal line.
4. Select the interpreter: `Ctrl+Shift+P` (Cmd+Shift+P on Mac) → **Python: Select Interpreter** → choose the one inside `.venv`.
5. Install packages:
   ```bash
   pip install langchain langchain-openai langchain-community langchain-text-splitters langgraph langsmith faiss-cpu python-dotenv pydantic requests
   pip freeze > requirements.txt
   ```
6. Create the folders:
   ```
   data/documents/    data/mock/    src/    eval/
   ```
7. Create `.gitignore` **now**:
   ```
   .env
   .venv/
   __pycache__/
   *.pyc
   .DS_Store
   vectorstore/
   ```
8. Create `.env`:
   ```
   OPENAI_API_KEY=your-key
   LANGSMITH_API_KEY=your-key
   LANGSMITH_TRACING=true
   LANGSMITH_PROJECT=trip-planner-agent
   ```
   (LangSmith variable names have changed over the years; confirm the current ones in the LangSmith docs.)
9. Create `CLAUDE.md` in the root with your rules for Claude Code:
   ```
   - Python project using LangChain + LangGraph + OpenAI. Do not add other agent frameworks.
   - Read PROJECT_BRIEF.md for scope. Read BUILD_GUIDE.md for the current phase.
   - Never hardcode API keys; load them from .env with python-dotenv.
   - Keep tools behind simple functions so mock data can be swapped for real APIs.
   - Add type hints and short docstrings. Keep files small and focused.
   - Work on one phase at a time. Do not build ahead.
   ```
10. Initialize Git and push (first push instructions are in Section 10 of `PROJECT_BRIEF.md`). Run `git status` first and confirm `.env` is **not** listed.

**Claude Code prompt**
> Read PROJECT_BRIEF.md, BUILD_GUIDE.md and CLAUDE.md. Do not write code yet. Summarize the project in 5 lines and confirm we are starting Phase 2.

**Checkpoint:** `(.venv)` active, packages installed, `.env` ignored by Git, first commit pushed.

**If it breaks**
- `python` not found → try `python3`, or reinstall Python with "Add to PATH" ticked.
- PowerShell blocks activation on Windows → run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then retry.
- `pip install faiss-cpu` fails → ask Claude Code to switch the vector store to Chroma (`chromadb`).

---

## Phase 2: Hello-world LLM call

**Goal:** prove your key works and see LangChain's model wrapper in action.

**Steps**
1. Create `src/hello.py`:
   ```python
   from dotenv import load_dotenv
   from langchain_openai import ChatOpenAI

   load_dotenv()
   llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
   print(llm.invoke("Say hello in one short sentence.").content)
   ```
   (Model names change over time; check the OpenAI docs for current ones. Use a cheap model for development.)
2. Run it: `python src/hello.py`

**Claude Code prompt**
> Create src/hello.py that loads .env and makes one LangChain ChatOpenAI call. Explain each line briefly.

**Checkpoint:** you get a greeting printed, **and** a trace appears in the LangSmith dashboard (open your project there). That confirms both keys work.

**If it breaks**
- `AuthenticationError` → key wrong or `.env` not loaded; check the file is in the project root and `load_dotenv()` is called.
- Nothing appears in LangSmith → check the tracing variables and project name.

---

## Phase 3: Collect documents and create mock data

**Goal:** the raw material for RAG and the tools.

### 3A. Documents (RAG corpus)
1. Choose **5 destinations** to start (mix domestic and international, e.g. Mumbai, Goa, Singapore, Dubai, Bangkok).
2. For each, save **3 files** as `.md` or `.txt` in `data/documents/`:
   - `singapore_guide.md` (from Wikivoyage: what to see, getting around, costs, safety)
   - `singapore_visa.md` (visa rules for your nationality from official or Wikipedia sources)
   - `singapore_advisory.md` (advisory level and summary from a government travel advisory page)
3. Put a line at the top of each file: `Source: <url>. Last updated: <date>.`
4. Naming convention matters: `<city>_<type>.md`. It lets you filter by city later.

Keep each file focused (roughly 300 to 1500 words). You are building a demo, not an encyclopedia.

### 3B. Mock data
1. Ask Claude Code to generate `data/mock/flights.json` and `data/mock/hotels.json`.
2. Requirements to give it:
   - Flights: origin, destination, date, airline, price (INR), duration, and a `tier` (budget/standard/premium).
   - Hotels: city, name, price per night (INR), star rating, area, `tier`.
   - Cover your 5 destinations, with **at least 3 price tiers** per route, so the budget retry loop has cheaper options to fall back on.
   - Include edge cases: one route with no flights, one sold-out hotel, and one over-budget-only destination.

**Claude Code prompt**
> Generate data/mock/flights.json and data/mock/hotels.json for these destinations: [your list]. Origin cities: Vijayawada, Hyderabad, Mumbai, Delhi. Prices in INR, realistic. Three tiers (budget/standard/premium) per route. Include edge cases: one route with no flights, one sold-out hotel.

**Checkpoint:** 15 or more document files with sources noted, and two valid JSON files (open them in VS Code; invalid JSON shows red errors).

---

## Phase 4: RAG (Destination knowledge)

**Goal:** ask a question, get an answer grounded in your documents.

**Steps**
1. Create `src/rag.py` with three functions:
   - `build_index()`: load all files from `data/documents/`, split into chunks, embed, and save a FAISS index to `vectorstore/`
   - `load_index()`: load the saved index
   - `retrieve(query, city=None, k=4)`: return the top chunks (optionally filtered by city)
2. The pattern:
   ```python
   from langchain_community.document_loaders import DirectoryLoader, TextLoader
   from langchain_text_splitters import RecursiveCharacterTextSplitter
   from langchain_community.vectorstores import FAISS
   from langchain_openai import OpenAIEmbeddings

   docs = DirectoryLoader("data/documents", glob="**/*.md", loader_cls=TextLoader).load()
   chunks = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100).split_documents(docs)
   db = FAISS.from_documents(chunks, OpenAIEmbeddings(model="text-embedding-3-small"))
   db.save_local("vectorstore")
   ```
3. Build the index once, then test retrieval on its own **before** involving an LLM answer:
   ```python
   for c in retrieve("Do Indian citizens need a visa for Singapore?"):
       print(c.metadata["source"], c.page_content[:200])
   ```
4. Create `src/answer_from_docs.py`: a small chain with a prompt that says *"Answer only from the context below. If the answer is not in the context, say you don't know."*

**Claude Code prompt**
> Write src/rag.py with build_index, load_index and retrieve as described in BUILD_GUIDE Phase 4. Then write a small test script that retrieves chunks for 3 sample questions and prints the source file for each chunk.

**Checkpoint:**
- Retrieval returns chunks from the **right** files for 5 test questions (visa question → visa file).
- The answer chain says "I don't know" for a question your documents can't answer (e.g. a city you didn't include). This is your first faithfulness test.

**If it breaks**
- Wrong chunks returned → your documents are too long or mixed; split files by topic.
- Answer invents facts → tighten the prompt and lower temperature to 0.

---

## Phase 5: Tools

**Goal:** plain Python functions the agent can call, with mock flights/hotels and real weather.

**Steps**
1. Create `src/tools.py` with four functions:
   - `search_flights(origin, destination, date, max_price=None, tier=None)` reads `flights.json`
   - `search_hotels(city, nights, max_price_per_night=None, tier=None)` reads `hotels.json`
   - `get_weather(city, start_date, end_date)` calls Open-Meteo (needs latitude/longitude; keep a small city → coordinates dictionary)
   - `check_advisory(city)` reads your advisory files or a small dictionary of city → advisory level. **Keep this rule-based. No LLM.**
2. Each function returns clean, simple Python data (lists and dicts) and **never raises on empty results**; it returns `[]` and lets the caller handle it.
3. If a call fails (network error), return a clear error value like `{"error": "weather unavailable"}`. The agent must say so, not invent data.
4. Test each function in a short script with normal input, empty results and bad input.

**Claude Code prompt**
> Write src/tools.py with search_flights, search_hotels, get_weather (Open-Meteo, no API key) and check_advisory (rule-based, reads data/documents/*_advisory.md or a dictionary). Return plain lists/dicts. Never raise on empty results. Add tests in a script I can run.

**Checkpoint:** all four functions run standalone. `search_flights` returns `[]` for the no-flight route. `get_weather` returns real data for a real city.

---

## Phase 6: State, field extraction, and the missing-info check

**Goal:** the agent understands the user's message, knows what's missing, and asks.

**Steps**
1. Create `src/state.py`. The State is the shared notebook from LangGraph:
   ```python
   from typing import TypedDict, Optional

   class TripState(TypedDict, total=False):
       user_message: str
       destination: Optional[str]
       origin: Optional[str]
       start_date: Optional[str]
       num_days: Optional[int]
       travellers: Optional[int]
       budget: Optional[int]
       preferences: Optional[str]
       missing_fields: list
       clarifying_question: Optional[str]
       advisory_blocked: bool
       destination_facts: str
       flights: list
       hotels: list
       weather: dict
       total_cost: float
       retry_count: int
       final_plan: str
   ```
2. **Extraction node:** use the LLM with structured output to pull fields out of free text:
   ```python
   from pydantic import BaseModel
   from typing import Optional

   class TripRequest(BaseModel):
       destination: Optional[str] = None
       origin: Optional[str] = None
       start_date: Optional[str] = None
       num_days: Optional[int] = None
       travellers: Optional[int] = None
       budget: Optional[int] = None
       preferences: Optional[str] = None

   extractor = llm.with_structured_output(TripRequest)
   ```
   Merge new values into the existing State without overwriting known values with `None`. This matters for multi-turn chats.
3. **Missing-info check (plain code, no LLM):**
   ```python
   REQUIRED = ["destination", "origin", "travellers"]  # plus dates OR num_days
   def check_missing(state):
       missing = [f for f in REQUIRED if not state.get(f)]
       if not state.get("start_date") and not state.get("num_days"):
           missing.append("dates_or_days")
       return {"missing_fields": missing}
   ```
   This is **orchestration via code**: a rule you control, not an LLM guess.
4. **Ask node:** an LLM call that turns `missing_fields` into one friendly question that asks for **all** missing items at once, not one at a time.

**Claude Code prompt**
> Create src/state.py with TripState, and src/nodes_input.py with three functions: extract_fields (LLM structured output, merging into existing state without overwriting with None), check_missing (plain code using the required fields in PROJECT_BRIEF.md) and ask_clarifying (LLM writes one polite question covering all missing fields). Include a small script that runs them on 5 sample messages.

**Checkpoint (test with these 5 messages):**
| Message | Expected |
|---|---|
| "Plan me a trip to Singapore under 50000" | Asks for origin, days, travellers |
| "Plan a trip" | Asks for destination and everything else |
| "Vijayawada to Goa, 4 days, 2 people" | Nothing missing |
| "Mumbai from 10 Nov to 14 Nov, from Hyderabad, just me" | Nothing missing |
| "Singapore trip" then "from Delhi, 5 days, 2 of us" | Second message fills in the fields without losing "Singapore" |

**If it breaks**
- Extraction hallucinates a value the user never said → tighten the prompt: "Only extract what is explicitly stated. Use null otherwise."
- Dates like "next Friday" → decide a rule (ask for exact dates, or compute from today's date) and put it in the prompt.

---

## Phase 7: Agent nodes (destination, booking, itinerary)

**Goal:** the three specialists, each a function that reads State and writes State.

**Steps**
1. **Advisory node** (code): call `check_advisory`. If blocked, set `advisory_blocked=True` and prepare a polite refusal message.
2. **Destination agent:** call `retrieve` for visa, best time to visit and key attractions; ask the LLM to summarize **only from retrieved text**. Store in `destination_facts`. Include sources.
3. **Booking agent:** call `search_flights`, `search_hotels` and `get_weather`; compute `total_cost` (flights × travellers + hotel × nights × rooms + a simple daily food/transport estimate, and keep that estimate as a clearly labelled constant). Use `retry_count` to pick a cheaper tier on each retry (0 → standard, 1 → budget).
4. **Itinerary agent:** the LLM builds a day-by-day plan from `destination_facts`, weather, flights, hotels, and the budget. Use the stronger model here. The prompt must say: *use only the provided flight and hotel data; if something is not in the data, say it is unavailable; show the total cost against the budget.*

**Claude Code prompt**
> Create src/nodes_agents.py with advisory_node, destination_agent, booking_agent and itinerary_agent as LangGraph-style node functions (take state dict, return dict of updates). Follow BUILD_GUIDE Phase 7. Booking agent must pick tier by retry_count. Itinerary prompt must only use provided data. Add a script that runs them in order on a hard-coded State.

**Checkpoint:** running the four nodes in order on a complete State produces a sensible itinerary whose numbers **match your mock data**. Verify prices by hand once.

**If it breaks**
- Itinerary invents hotels or prices → strengthen the "only use provided data" instruction and pass data as clean JSON.
- Total cost is wrong → compute it in **Python**, not in the LLM. Never let the LLM do arithmetic you can do in code.

---

## Phase 8: LangGraph wiring and the budget retry loop

**Goal:** connect everything into one graph with branches and a capped loop.

**The flow**
```
START → extract → check_missing ─┬─(missing)──▶ ask_user → END   (chat loop asks the user, then re-runs)
                                 └─(complete)─▶ advisory ─┬─(blocked)──▶ refuse → END
                                                          └─(ok)──▶ destination → booking → budget_check
budget_check ─┬─(over budget AND retry_count < 2)──▶ booking   (loop back)
              └─(within budget OR retries used up)──▶ itinerary → END
```

**Steps**
1. Create `src/graph.py`:
   ```python
   from langgraph.graph import StateGraph, START, END
   from .state import TripState

   g = StateGraph(TripState)
   g.add_node("extract", extract_fields)
   g.add_node("check_missing", check_missing)
   g.add_node("ask_user", ask_clarifying)
   g.add_node("advisory", advisory_node)
   g.add_node("refuse", refuse_node)
   g.add_node("destination", destination_agent)
   g.add_node("booking", booking_agent)
   g.add_node("budget_check", budget_check)
   g.add_node("itinerary", itinerary_agent)

   g.add_edge(START, "extract")
   g.add_edge("extract", "check_missing")
   g.add_conditional_edges("check_missing", route_after_check,
                           {"ask": "ask_user", "go": "advisory"})
   g.add_conditional_edges("advisory", route_after_advisory,
                           {"blocked": "refuse", "ok": "destination"})
   g.add_edge("destination", "booking")
   g.add_edge("booking", "budget_check")
   g.add_conditional_edges("budget_check", route_after_budget,
                           {"retry": "booking", "done": "itinerary"})
   g.add_edge("ask_user", END)
   g.add_edge("refuse", END)
   g.add_edge("itinerary", END)

   app = g.compile()
   ```
2. `budget_check` increments `retry_count` when over budget. `route_after_budget` returns `"retry"` only if `total_cost > budget` and `retry_count < 2`.
3. **If retries run out and it is still over budget**, the itinerary must say so clearly (e.g. "the cheapest option is ₹58,000, which is ₹8,000 over your budget; consider fewer days").
4. Note on the Coordinator: in this version, **code does the routing** (the conditional edges). That's reliable and cheap. A later upgrade could add an LLM Coordinator that decides which specialists to call for unusual requests. That is the "orchestration via LLM" part, and worth adding only after the base version works.

**Claude Code prompt**
> Create src/graph.py wiring the nodes as in BUILD_GUIDE Phase 8, including the three conditional edges and the capped retry loop (max 2 retries, retry_count in state). Add a script that runs the graph on 4 test inputs and prints the final state.

**Checkpoint (run all four):**
| Test input | Expected path |
|---|---|
| "Plan a trip" | extract → check_missing → ask_user → END |
| Complete request, generous budget | Straight through to itinerary, no retry |
| Singapore, budget too low | booking runs 2 more times, then itinerary states the shortfall |
| A destination you marked as advisory-blocked | Polite refusal, no booking call |

Confirm each path in the **LangSmith trace** (Phase 10), not just by reading the output.

**If it breaks**
- Infinite loop → check that `retry_count` is actually being saved back into State and the condition uses `<`.
- State values disappear → nodes must **return** the keys they update; check the field names in `TripState`.

---

## Phase 9: Chat loop (talk to the agent)

**Goal:** a multi-turn conversation in the terminal.

**How it works:** when the graph ends at `ask_user`, the chat loop shows the question, reads the user's answer, merges it into the existing State, and runs the graph again. The State (destination, budget, etc.) carries over.

**Steps**
1. Create `src/main.py`:
   ```python
   state = {"retry_count": 0}
   while True:
       text = input("You: ")
       if text.lower() in {"quit", "exit"}:
           break
       state["user_message"] = text
       state = app.invoke(state)
       print("Agent:", state.get("clarifying_question") or state.get("final_plan"))
       if state.get("final_plan"):
           state = {"retry_count": 0}   # start fresh for the next trip
   ```
2. Reset `retry_count` and per-trip results at the start of each new trip request.
3. (Later upgrade: LangGraph's checkpointing and `interrupt` features can replace this manual loop. Check the LangGraph docs when you're ready.)

**Claude Code prompt**
> Create src/main.py with a terminal chat loop that keeps state between turns, as described in BUILD_GUIDE Phase 9. Reset per-trip fields after a final plan is produced.

**Checkpoint:** run this conversation end to end:
1. "Plan me a trip to Singapore under 50000"
2. (Agent asks for missing info) "From Hyderabad, 4 days, 2 people"
3. Agent returns a plan with cost vs budget, visa notes and weather.
4. "Make it cheaper" → agent re-plans without asking everything again.

---

## Phase 10: Review traces in LangSmith

**Goal:** see inside your agent, the way we discussed at the start.

**Steps**
1. Run 5 different queries (the four from Phase 8, plus one multi-turn).
2. In LangSmith, open your project and inspect each trace:
   - Which nodes ran, in what order?
   - What exact prompt went to the LLM in `itinerary`?
   - How many LLM calls per query? How long? What cost?
3. Find one problem (there will be one). Fix it. Re-run. Compare traces.
4. **Take screenshots** of: a normal run, a run showing the retry loop firing, and a run that ended at `ask_user`. They go in your README.

**Checkpoint:** you can explain, from a trace, why the agent produced a specific answer.

---

## Phase 11: Evaluation

**Goal:** measure quality with numbers, not impressions. This is what separates your project from a tutorial follow-along.

**Steps**
1. Create `eval/dataset.json` with **15 to 20 test cases**, each with an input and expectations:
   ```json
   {
     "input": "Plan me a trip to Singapore under 50000. From Hyderabad, 4 days, 2 people.",
     "expect_clarifying_question": false,
     "expect_blocked": false,
     "budget": 50000
   }
   ```
   Cover: complete requests, incomplete requests, over-budget cases, an advisory-blocked destination, an unknown city, and a visa question.
2. Write **evaluators** in `eval/run_eval.py`:

   | Metric | How to check | Type |
   |---|---|---|
   | Clarifying-question accuracy | Did it ask exactly when a required field was missing? | Rule-based |
   | Advisory refusal | Blocked destinations refused, others not | Rule-based |
   | Budget compliance | Final total ≤ budget, or the shortfall is stated | Rule-based |
   | Retry loop behaviour | Retries ≤ 2, and only when over budget | Rule-based (from state) |
   | Faithfulness | Does the answer only use retrieved documents and tool data? | LLM judge with a narrow rubric |
   | Latency and cost | Read from LangSmith traces | Automatic |

3. Use LangSmith's dataset and `evaluate` features to run everything. Check the current LangSmith docs for exact syntax.
4. **Calibrate your LLM judge:** manually rate 10 outputs yourself for faithfulness, compare with the judge, and note the agreement rate in your README.
5. Record a results table (metric, score, date, model). Improve one weak metric, re-run, and record the before/after.

**Claude Code prompt**
> Create eval/dataset.json with 18 test cases as described in BUILD_GUIDE Phase 11, and eval/run_eval.py with rule-based evaluators for clarifying-question accuracy, advisory refusal, budget compliance and retry behaviour, plus one LLM-judge faithfulness evaluator with a narrow rubric. Use LangSmith's evaluate API. Print a summary table.

**Checkpoint:** a results table with real numbers, and one documented improvement.

---

## Phase 12 (optional): Streamlit UI

**Goal:** a demo that non-technical people can use.

**Steps**
1. `pip install streamlit`, then create `app.py` using Streamlit's chat components, keeping State in `st.session_state`.
2. Run with `streamlit run app.py`.
3. Show the plan, total cost vs budget, and a collapsible "sources used" section.

**Claude Code prompt**
> Create app.py, a Streamlit chat UI around the existing graph. Keep TripState in st.session_state, show the final plan, cost vs budget, and a collapsible sources section.

**Checkpoint:** a browser chat that completes the Singapore conversation from Phase 9.

---

## Phase 13: README, screenshots, GitHub

**Goal:** a repo a recruiter can understand in two minutes.

**Steps**
1. Write `README.md` with:
   - Problem statement (from the brief)
   - Architecture diagram (from Phase 8) and a note on why LangGraph over a plain chain
   - Tech stack
   - Evaluation results table and one paragraph of what you learned
   - LangSmith screenshots
   - A short demo GIF or video (screen-record the Phase 9 conversation)
   - How to run (clone, create venv, `pip install -r requirements.txt`, set up `.env`, run)
   - Known limitations (flights/hotels mocked, visa info may be out of date) and future work
2. Add a `.env.example` listing variable **names only**, no values.
3. Final safety check before making it public:
   ```bash
   git status
   git log --all --stat | grep -i "\.env"
   ```
   Confirm no secrets were ever committed. If a key was committed at any point, **rotate that key** immediately; deleting the file afterwards is not enough because it stays in Git history.
4. Push, then open the repo in a private browser window to see what visitors see.
5. Add the repo link and a two-line description to your resume and LinkedIn.

**Checkpoint:** someone who has never seen the project can clone it, follow the README, and run it.

---

## Daily workflow (repeat every session)

1. Open VS Code, open the terminal, activate `.venv`.
2. `git pull` (if working from more than one machine), then `git status`.
3. Tell Claude Code which phase you are on.
4. Build, run it, check the checkpoint.
5. Look at the LangSmith trace of at least one run.
6. Commit and push with a clear message.

## Cost control tips

- Use the cheaper model for extraction, routing and the ask node, and the stronger model only for the itinerary.
- Build the vector index **once**; don't rebuild it on every run.
- Run your evaluation set only when something meaningful changed.
- Keep an eye on the OpenAI usage page during the first week.

## Troubleshooting quick reference

| Symptom | Likely cause | Fix |
|---|---|---|
| `ModuleNotFoundError` | venv not active or package missing | Activate `.venv`, `pip install <package>` |
| `AuthenticationError` | Key missing or wrong | Check `.env` and `load_dotenv()` |
| Import error for LangChain or LangGraph class | Library version changed | Check the current docs or ask Claude Code to fix imports |
| Agent loops forever | `retry_count` not saved or bad condition | Return it from the node; check `<` vs `<=` |
| State value lost between turns | Node didn't return the key | Return every key you change |
| Answer contains invented facts | Prompt too loose | "Use only the provided data"; temperature 0 |
| Nothing in LangSmith | Tracing variables wrong | Recheck names in docs and `.env` |
| Rate limit or quota error | No credits or limit hit | Check OpenAI billing and usage |

## Working well with Claude Code

- One phase per session; paste the phase text into the prompt.
- After it writes code, ask: *"Explain what this does line by line, and what could go wrong."*
- When something breaks, give it the **full error message** and the file name.
- Ask for **small changes**, then run them. Large rewrites make bugs hard to find.
- You stay the decision-maker on **behaviour** (what the agent should do); let Claude Code handle syntax.

## Definition of done

- [ ] Every phase checkpoint passed
- [ ] All four Phase 8 paths verified in LangSmith
- [ ] Evaluation table recorded, with one before/after improvement
- [ ] README with architecture, results and screenshots
- [ ] No secrets in Git history
- [ ] Repo public and linked on your resume
