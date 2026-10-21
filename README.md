# AI Trip Planner Agent

An AI agent that plans a complete trip in one conversation. You describe the trip in your own words ("Plan me a trip to Singapore under 50,000"). The agent asks for anything that's missing, then returns flights, a hotel, the weather, a day-by-day itinerary and source-cited destination facts, all within your budget.

Built with **LangGraph**, **LangChain** and **OpenAI**, with **FAISS** retrieval, **LangSmith** tracing and evaluation, and a **Streamlit** chat UI.

<!-- Demo: record the Streamlit chat (Cmd+Shift+5 on a Mac), save it as docs/demo.gif, then replace this comment with:
![Demo](docs/demo.gif) -->

## The problem

Planning a trip means opening many sites (flights, hotels, weather, visa pages, travel blogs), comparing options by hand and checking the total against a budget. This agent does it in one conversation:

- **Date-driven:** "Plan me a trip to Goa from Hyderabad, 12 to 15 Nov, 2 people". The dates are fixed, and the agent finds the best plan inside them.
- **Budget-driven:** "Plan me a trip to Singapore under 50,000". The budget is the limit. The agent tries cheaper options, and says so clearly if the trip still can't fit.
- **Travel questions:** "Do Indian citizens need a visa for Bangkok?" These are answered from the documents, with sources.

## Why an agent, not a chain

A fixed sequence of steps would be enough if every request were complete and every plan fit the budget. They don't, so the agent has to make decisions while it runs:

- **Ask instead of guessing** when the destination, origin, dates or number of travellers are missing.
- **Route each message** to planning, a travel answer, a polite refusal or a guardrail block.
- **Loop back** to search cheaper options when the plan is over budget, at most twice.
- **Remember the trip across turns**, so "make it cheaper" or "make it 3 people" re-plans without starting over.

LangGraph models this directly: nodes for each step, conditional edges for the decisions, a capped loop for the budget retry, and one shared state.

## Architecture

```mermaid
flowchart TD
    START([User message]) --> guard{guard<br/>scope + injection check}
    guard -- off-topic / injection --> END1([fixed refusal])
    guard -- travel question --> qa[answer_question<br/>RAG with sources] --> END2([answer])
    guard -- yes/no to a date offer --> offer{offer_reply}
    offer -- no --> END6([thank you])
    offer -- yes --> check
    guard -- trip request --> extract[extract fields] --> check{check_missing}
    check -- missing info --> ask[ask_user<br/>clarifying question] --> END3([question])
    check -- complete --> advisory{advisory<br/>travel advisory check}
    advisory -- blocked --> refuse[refuse] --> END4([refusal])
    advisory -- ok --> flights{flight_check}
    flights -- no route / no dates --> END5([suggestion])
    flights -- ok --> dest[destination<br/>RAG facts] --> booking[booking<br/>flights, hotel, weather, cost]
    booking --> budget{budget_check}
    budget -- over budget, retries left --> booking
    budget -- done --> itin[itinerary<br/>day-by-day plan] --> PLAN([final plan])
```

| Node | What it does | LLM? |
|---|---|---|
| `guard` | Rule-based injection check, then a classifier that can only return a fixed label. Refusals are fixed text written in code. | gpt-5.4-mini |
| `extract`, `ask_user` | Pull trip fields from the message; write a clarifying question for what's missing | gpt-5.4-mini |
| `advisory` | Rule-based travel-advisory check. Destinations with no advisory data are refused (fails safe). | No |
| `destination` | Retrieves visa, best-time and attraction facts from the documents (FAISS) and summarises them with sources | gpt-5.4-mini |
| `booking` | Searches flights and hotels (sample data) and the weather (Open-Meteo API), and computes every cost in Python | No |
| `budget_check` | Retries with a cheaper tier if over budget (max 2 retries) | No |
| `itinerary` | Writes only the day-by-day activities, as structured output. Prices, tables and weather are rendered in Python, so the LLM never handles numbers. | gpt-6.1-sol |

Using a cheaper model for routine steps and the stronger model only for the itinerary keeps cost down.

## Evaluation

The agent is tested on **21 scenarios** in [`eval/dataset.json`](eval/dataset.json): complete and incomplete requests, invalid dates, over-budget trips, an advisory-blocked destination, an unknown city, travel questions (including one the documents can't answer), off-topic and prompt-injection messages, unserved routes and multi-turn conversations. Runs use LangSmith's `evaluate` API with 6 rule-based evaluators and one LLM judge ([`eval/evaluators.py`](eval/evaluators.py)).

| Metric | How it's checked | Score |
|---|---|---|
| Route correct | Ended on the expected path (plan, question, refusal, block…) | 21/21 (100%) |
| Clarifying-question accuracy | Asked exactly when required info was missing | 21/21 (100%) |
| Guardrails | Off-topic and injection blocked; genuine requests not blocked | 21/21 (100%) |
| Advisory refusal | Blocked destinations refused, others not | 11/11 (100%) |
| Budget compliance | Total within budget, or the shortfall clearly stated | 6/6 (100%) |
| Retry behaviour | At most 2 retries, and only when over budget | 7/7 (100%) |
| Faithfulness (LLM judge) | Every claim supported by the retrieved documents or tool data | 10/10 (100%) |
| Average latency | Per test case | 7.5s |

Experiment `trip-planner-e4e86ad9`, 15 Oct 2026. Models: gpt-5.4-mini for routing, extraction and answers; gpt-6.1-sol for the itinerary and the judge. Full history in [`eval/results.md`](eval/results.md).

**Judge calibration:** I rated the 10 judged outputs myself without seeing the judge's verdicts. Agreement with the LLM judge: **10/10 (100%)**.

### What I learned: check the metric before fixing the product

| Run | Change | Faithfulness |
|---|---|---|
| Baseline | | 2/10 (20%) |
| Judge fixes | Measurement only: the judge was missing the weather data and the user's question, and was judging a fixed disclaimer | 5/10 (50%) |
| Agent fix | Weather shown exactly as the tool returns it; itinerary no longer presents last year's weather as a forecast | 10/10 (100%) |

The baseline of 20% looked like the agent was inventing facts. Reading each failure showed that most of them were bugs in **how it was measured**: the judge was never given the weather data, so it marked correct weather figures as unsupported. After fixing the measurement, the remaining failures were real. Temperatures were rounded (33.6°C shown as 34°C), and the itinerary said things like "12 Nov will be the driest day", based on *last year's* weather. Both were fixed in the agent, and every other metric stayed at 100%.

10 judged cases is a small sample. The result shows these problems are fixed, not that the agent can never be wrong.

## Tracing (LangSmith)

Every conversation turn is one LangSmith run, grouped into threads by session and tagged by route (`plan`, `retry`, `ask_user`, `advisory_refused`, `question`, `blocked`). Reviewing the traces showed the itinerary step taking 70–87% of the time, because the LLM was copying tables Python already had. Moving all fixed sections into Python ([`src/plan_render.py`](src/plan_render.py)) cut it sharply:

| Same Singapore query (with budget retry) | Before | After |
|---|---|---|
| Total time | 27.3s | 14.9s (−45%) |
| Itinerary step | 19.3s | 6.0s |
| LLM cost per plan | $0.0217 | $0.0100 (−54%) |

| Before | After |
|---|---|
| ![Before: itinerary step 19.3s](docs/screenshots/before_retry_itinerary.png) | ![After: itinerary step 6.0s](docs/screenshots/after_retry_itinerary.png) |

The retry loop in a trace (booking → budget_check runs twice):

![Retry path](docs/screenshots/after_retry_path.png)

More in [`docs/phase10_langsmith.md`](docs/phase10_langsmith.md).

## Tech stack

| Area | Tools |
|---|---|
| Agent orchestration | LangGraph, LangChain |
| LLMs | OpenAI gpt-5.4-mini (routing, extraction, answers), gpt-6.1-sol (itinerary, eval judge) |
| Retrieval (RAG) | FAISS, OpenAI `text-embedding-3-small`, 15 Markdown documents (guides, visa rules, advisories) |
| Tools | Flight and hotel search (sample JSON data), Open-Meteo weather API, rule-based advisory check |
| Tracing and evaluation | LangSmith (traces, datasets, experiments, `evaluate`) |
| UI | Streamlit, plus a terminal chat |
| Language | Python 3.13 |

## How to run

**1. Clone and install**
```bash
git clone https://github.com/Viswa-Sourab/trip-planner-agent.git
cd trip-planner-agent
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

**2. Add your API keys**
```bash
cp .env.example .env
```
Then open `.env` and fill in `OPENAI_API_KEY`. `LANGSMITH_API_KEY` is needed for tracing and for the evaluation.

**3. Chat with the agent**
```bash
streamlit run app.py               # browser UI: open http://localhost:8501
python src/main.py                 # or the terminal chat
```
The document index is built automatically on the first run.

**Try:**
- "Plan me a trip to Singapore under 50000", then "From Hyderabad, starting 10 Nov for 4 days, 2 people", then "Make it cheaper"
- "Delhi to Goa from 20 to 22 Nov for 2 people, luxury trip, budget 60000"
- "Do Indian citizens need a visa for Bangkok?"

**4. Run the evaluation (optional, uses LangSmith, about $0.30–0.40 per full run)**
```bash
python eval/run_eval.py --note "my run"      # all 21 cases
python eval/export_excel.py                  # results as an Excel workbook
python eval/calibrate.py make                # rate the judge yourself, then: calibrate.py score
```

## Coverage

- **Destinations:** Singapore, Goa, Bangkok and Mumbai. Dubai is refused (travel advisory).
- **Departure cities:** Delhi, Mumbai, Hyderabad and Vijayawada (not every route has flights).
- **Dates:** sample flight data covers November 2026.

## Known limitations

- **Flights and hotels are sample data** (generated JSON), not live prices. Nothing is booked. The tools sit behind simple functions, so real APIs can replace them.
- **Visa and advisory information can go out of date.** Visa answers include a "verify with the official source" note.
- **Weather** is a live forecast within about 15 days of travel, and otherwise last year's weather for the same dates, clearly labelled as not a forecast.
- **Small evaluation set:** 21 scenarios and 10 judged outputs.
- **Conversation memory** lasts for the session only.

## Future work

- Real flight and hotel APIs
- Suggesting destinations ("where should I go for 5 days?")
- More destinations and live advisory data
- Persistent conversations with LangGraph checkpointing
- A larger evaluation set, built from real conversations in LangSmith

## Project structure

```
app.py                Streamlit chat UI
src/
  graph.py            LangGraph wiring, routing and the budget retry loop
  guardrails.py       scope and prompt-injection guard
  nodes_input.py      field extraction, missing-info check, clarifying questions
  nodes_agents.py     advisory, destination (RAG), booking and itinerary nodes
  nodes_flights.py    flight availability and date suggestions
  nodes_qa.py         travel questions answered from documents
  plan_render.py      plan sections rendered in Python (tables, costs, weather)
  tools.py            flight/hotel search, weather, advisory check
  rag.py              FAISS index: build, load, retrieve
  main.py             terminal chat and the shared chat_turn()
data/documents/       destination guides, visa rules, advisories (RAG sources)
data/mock/            sample flights and hotels
eval/                 dataset, evaluators, runner, calibration, Excel export, results
docs/                 LangSmith review and screenshots
```
