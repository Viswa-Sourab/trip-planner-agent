# AI Trip Planner Agent: Project Brief

> Keep this file in the root of your project. Tell Claude Code to read it first
> (see Section 9), so it always has the full context of what you are building.

---

## 1. Problem Statement

Planning a trip today means opening many sites (flights, hotels, weather, visa pages, travel blogs), comparing options by hand, and checking the total against a budget.

**We are building an AI agent that does this in one conversation.**

> A customer types a trip request in natural language, with constraints such as
> destination, dates or budget. The agent asks for anything that is missing, then
> returns a complete, realistic trip plan: transport options, stay options, a
> day-by-day itinerary, and relevant travel info (visa rules, weather, advisories),
> all within the customer's constraints.

### Example queries

| Type | Example | What makes it different |
|---|---|---|
| Date-driven | "Plan me a trip to Mumbai from 10 Nov to 14 Nov" | Dates are fixed; the agent works out the best plan inside them |
| Budget-driven | "Plan me a trip to Singapore under ₹50,000" | Budget is the hard limit; the plan may not be feasible, and the agent must say so or find cheaper options |

### Why this needs an agent (not just a chain or RAG)

- It must **ask clarifying questions** when information is missing, instead of guessing.
- It must **decide which tools to use** depending on the request.
- It must **loop back** (retry with cheaper options) when the plan goes over budget.

If the flow were a fixed sequence of steps, a plain chain would be enough. Runtime decisions and loops are what justify LangGraph.

---

## 2. Scope

### In scope
- Answer destination questions (best time to visit, customs, visa rules) using RAG
- Search flight and hotel options for given dates and origin
- Check weather for the travel dates
- Build a day-by-day itinerary that respects budget and weather
- Ask clarifying questions when required information is missing
- Adjust the plan when the user changes constraints mid-conversation
- Refuse to plan trips to destinations with active travel advisories
- Refuse off-topic requests and prompt-injection / jailbreak attempts

### Out of scope (for now)
- Booking anything or taking payments
- Guaranteed live prices (flights and hotels are mocked)
- Choosing the destination for the user ("where should I go for 5 days?") is a later phase
- Visa guarantees (always show a "verify with official source" disclaimer)

### Required and optional user inputs

These are starting decisions. Change them if your product needs differ.

| Field | Required? | If missing |
|---|---|---|
| Destination | Required | Ask |
| Origin city | Required | Ask (needed for flight search) |
| Start date and number of days (or a date range) | Required | Ask (flights need a date, hotels need the number of nights) |
| Number of travellers | Required | Ask |
| Budget | Optional | Plan without a cap, and mention total cost |
| Preferences (relaxed/packed, food, interests) | Optional | Use sensible defaults |

---

## 3. Architecture

```
User query
   │
   ▼
Check-missing-info node ──(something missing)──▶ Ask clarifying question ──▶ (user replies, loop back)
   │ (all required fields present)
   ▼
Coordinator Agent  (decides which specialists to call)
   │
   ├──▶ Destination Agent → RAG over travel guides, visa rules, advisories
   ├──▶ Booking Agent     → tools: search_flights, search_hotels, get_weather
   └──▶ Itinerary Agent   → combines outputs into a day-by-day plan
   │
   ▼
Budget check (conditional edge)
   ├── over budget → back to Booking Agent to find cheaper options (max 2 retries)
   └── within budget → final response
```

### Shared State (carried through the whole run)
Destination, origin, dates/duration, travellers, budget, retrieved destination facts, flight and hotel results, running total cost, retry count, conversation history.

### Guardrails
- Never present a plan over budget without clearly flagging it
- Advisory check is a **rule-based** check, not an LLM judgment
- If a tool fails, say so clearly; never invent prices
- Cap budget retries so the loop cannot run forever
- **Scope guard** runs first on every message: rule-based injection/length checks, then an
  LLM classifier that can only return a fixed label. Off-topic and injection messages get a
  fixed reply written in code. Raw user text never reaches the clarifying-question LLM, and
  free-text fields (preferences, city names) are validated before reaching any prompt

---

## 4. Technical Stack

| Layer | Tool | Purpose |
|---|---|---|
| Language | Python 3.10+ | Main language |
| Orchestration | **LangGraph** | Nodes, conditional edges, loops, shared state |
| Building blocks | **LangChain** | Model wrappers, prompt templates, document loaders, tools, retrievers |
| LLM | **OpenAI API** (`gpt-4o-mini` for routing and simple steps, `gpt-4o` for itinerary reasoning) | Reasoning and generation |
| Vector store | **FAISS** or **Chroma** | Local, free RAG storage |
| Observability + evaluation | **LangSmith** (free tier) | Tracing every run, running test datasets |
| Coding assistant | **Claude Code** in VS Code | Helps write and debug the code (not part of the agent itself) |
| Optional UI | Streamlit | Simple chat interface for demos |
| Version control | Git + GitHub | Source control and portfolio link |

### Python packages
```
langchain
langchain-openai
langchain-community
langgraph
langsmith
faiss-cpu          # or chromadb
python-dotenv
pydantic
requests
streamlit          # optional
```

---

## 5. Resources: Where to Get Everything

> API pricing, free-tier limits and sign-up rules change often. Check each site
> before depending on it.

### 5.1 Documents for RAG (destination guides, visa, advisories)

Pick **5 to 8 destinations** and collect **3 to 5 documents each**. Save them as `.md`, `.txt` or `.pdf` in `data/documents/`.

| What | Where | Notes |
|---|---|---|
| Destination guides | Wikivoyage (https://www.wikivoyage.org) | Openly licensed; best free source for what to see, getting around, safety |
| Background and climate | Wikipedia | Culture, history, climate |
| Official tourism info | Tourism board sites (e.g. Incredible India, Visit Japan) | Save a few pages as PDF or markdown |
| Visa requirements | Your government's foreign ministry site, the destination's immigration site, Wikipedia "Visa requirements for [nationality] citizens" | Add a "last updated" note to each file |
| Travel advisories | US State Department (https://travel.state.gov), UK FCDO (https://www.gov.uk/foreign-travel-advice) | Used for the advisory guardrail |

### 5.2 APIs

| Need | Source | Status |
|---|---|---|
| LLM | OpenAI API (https://platform.openai.com) | You already have this |
| Weather | Open-Meteo (https://open-meteo.com), no API key needed. Alternative: OpenWeatherMap (https://openweathermap.org/api) | Free tiers available |
| Flights | **Mocked JSON** in `data/mock/flights.json` | See note below |
| Hotels | **Mocked JSON** in `data/mock/hotels.json` | See note below |
| Tracing and evaluation | LangSmith (https://smith.langchain.com) | Free tier is enough for this project |

**Note on flights and hotels:** Amadeus, the source of free flight and hotel data that was commonly recommended for projects like this, shut down its self-service developer portal on July 17, 2026, and is now enterprise-only. New developers can no longer get free keys. Use mocked data behind the same function interface a real API would use (`search_flights(origin, destination, date)`), so a real API can be swapped in later. Ask Claude Code to generate the mock data, including edge cases: sold-out options, over-budget results, and empty results.

### 5.3 Learning documentation

| Topic | Where |
|---|---|
| LangChain | https://docs.langchain.com |
| LangGraph | https://docs.langchain.com (LangGraph section) |
| LangSmith | https://docs.langchain.com (LangSmith section) |
| OpenAI API | https://platform.openai.com/docs |
| Claude Code | Official Anthropic docs at https://docs.claude.com |

---

## 6. Evaluation Plan

Build a test dataset of **15 to 20 sample queries**, including incomplete ones, over-budget ones, advisory-country ones, and off-topic / prompt-injection ones. Run it in LangSmith after each major change.

| Metric | What to check |
|---|---|
| Faithfulness | Did destination answers stick to retrieved documents, or invent visa rules? |
| Tool Selection Accuracy | Did the Coordinator call the right agents and tools? |
| Task Completion | Does the final plan actually respect the stated budget? |
| Trajectory Correctness | Did the retry loop fire only when needed, and not more than the cap? |
| Clarifying-question accuracy | Did it ask when information was missing, and not ask when it was complete? |
| Latency and cost | Tracked per query in LangSmith |

---

## 7. Build Order

Do not build everything at once.

1. **Project setup** (Section 8), plus a hello-world LLM call
2. **RAG only**: Destination Agent answering from your documents
3. **Tools**: weather (real), flights and hotels (mock)
4. **Check-missing-info node** with the clarifying-question loop
5. **LangGraph wiring**: Coordinator plus the three specialist agents
6. **Budget check** conditional edge and capped retry loop
7. **LangSmith tracing** (turn on from step 3 onward, not at the end)
8. **Evaluation dataset**, run it, and record results
9. **Optional Streamlit UI**
10. **README, screenshots, GitHub**

---

## 8. Setting Up in VS Code

### 8.1 One-time prerequisites
1. Install **Python 3.10+** from https://www.python.org (on Windows, tick "Add Python to PATH").
2. Install **VS Code** from https://code.visualstudio.com.
3. Install **Git** from https://git-scm.com.
4. Install the VS Code extensions: **Python** (Microsoft) and **Claude Code** (from the Extensions panel; follow the official docs for the latest install steps).

### 8.2 Create the project
1. Create a folder, e.g. `trip-planner-agent`.
2. In VS Code: **File → Open Folder**, select that folder.
3. Open the terminal: **Terminal → New Terminal**.
4. Create and activate a virtual environment:
   ```bash
   python -m venv .venv

   # Windows
   .venv\Scripts\activate
   # macOS / Linux
   source .venv/bin/activate
   ```
5. VS Code may ask which interpreter to use. Choose the one inside `.venv`. (If it doesn't ask: `Ctrl+Shift+P`, then "Python: Select Interpreter".)
6. Install packages:
   ```bash
   pip install langchain langchain-openai langchain-community langgraph langsmith faiss-cpu python-dotenv pydantic requests streamlit
   pip freeze > requirements.txt
   ```

### 8.3 Add your API keys safely
1. Create a file named `.env` in the project root:
   ```
   OPENAI_API_KEY=your-openai-key
   LANGSMITH_API_KEY=your-langsmith-key
   LANGSMITH_TRACING=true
   LANGSMITH_PROJECT=trip-planner-agent
   ```
   (LangSmith's environment variable names have changed over time; confirm the current names in the LangSmith docs.)
2. Create `.gitignore` **before your first commit**, and include at least:
   ```
   .env
   .venv/
   __pycache__/
   *.pyc
   .DS_Store
   vectorstore/
   ```
   **Never commit `.env`.** A leaked API key on a public GitHub repo can be abused within minutes.

### 8.4 Suggested folder structure
```
trip-planner-agent/
├── PROJECT_BRIEF.md        ← this file
├── README.md               ← written at the end (for GitHub)
├── requirements.txt
├── .env                    ← never committed
├── .gitignore
├── data/
│   ├── documents/          ← Wikivoyage, visa, advisory files (RAG)
│   └── mock/               ← flights.json, hotels.json
├── src/
│   ├── state.py            ← the shared State definition
│   ├── tools.py            ← search_flights, search_hotels, get_weather
│   ├── rag.py              ← load, chunk, embed, retrieve
│   ├── agents.py           ← Destination, Booking, Itinerary agents
│   ├── graph.py            ← LangGraph nodes and edges
│   └── main.py             ← entry point
├── eval/
│   ├── dataset.json        ← 15 to 20 test queries with expectations
│   └── run_eval.py
└── app.py                  ← optional Streamlit UI
```

---

## 9. Working with Claude Code in VS Code

1. Open the Claude Code panel or terminal in your project folder.
2. Give it this file as context. A good first prompt:
   > Read PROJECT_BRIEF.md fully. Do not write code yet. Summarize the project back
   > to me and propose the first step from the Build Order.
3. Also consider saving key rules in a `CLAUDE.md` file in the project root (Claude Code reads it automatically). For example: "Use LangGraph for orchestration, keep the tools mockable, never hardcode API keys, and add type hints."
4. **Work one build step at a time.** After each step, run the code yourself and check the LangSmith trace before moving on.
5. Ask it to explain code you don't understand. You will be asked about this project in interviews.

---

## 10. Putting It on GitHub

### 10.1 First push
1. Create a GitHub account (https://github.com) if you don't have one.
2. On GitHub: **New repository**, name it `trip-planner-agent`, add a short description, and choose **Public**. Don't tick "Add a README" (you already have files locally).
3. In the VS Code terminal:
   ```bash
   git init
   git add .
   git status                      # check that .env is NOT listed
   git commit -m "Initial commit: project brief and setup"
   git branch -M main
   git remote add origin https://github.com/<your-username>/trip-planner-agent.git
   git push -u origin main
   ```
4. From then on, commit after every build step:
   ```bash
   git add .
   git commit -m "Add RAG destination agent"
   git push
   ```

### 10.2 What makes the repo resume-worthy
Your README should include:
- One-paragraph **problem statement** (copy from Section 1)
- **Architecture diagram** (from Section 3)
- **Tech stack** and a short note on **why LangGraph instead of a chain**
- **Evaluation results table**: your metrics and scores from the LangSmith runs
- **LangSmith trace screenshots** of a real run, including the retry loop firing
- A **demo GIF or short video** of a multi-turn conversation with a clarifying question and a budget retry
- **How to run it** (install, `.env` setup, run command)
- **Known limitations** (flights and hotels are mocked, visa info may be outdated) and **future work** (real flight API, destination suggestions, booking)

### 10.3 On your resume
One or two lines, for example:

> **AI Trip Planner Agent** — Multi-agent system (LangGraph, LangChain, OpenAI) that turns natural-language trip requests into budget-aware itineraries; includes RAG over travel guides, clarifying-question loop, budget-retry logic, and LangSmith-based evaluation (faithfulness, tool accuracy, task completion). [GitHub link]

Only claim results you have measured yourself.

---

## 11. Definition of Done

- [ ] Agent asks clarifying questions when required fields are missing
- [ ] Agent answers destination and visa questions from your documents only
- [ ] Flight, hotel and weather tools work (flights and hotels mocked)
- [ ] Budget retry loop works and is capped
- [ ] Advisory-country requests are refused
- [ ] Off-topic and prompt-injection messages are refused, while genuine trip messages are not
- [ ] LangSmith tracing is on, and you have screenshots
- [ ] Evaluation dataset of 15 to 20 queries has been run, with results recorded
- [ ] README is complete and the repo is public on GitHub
