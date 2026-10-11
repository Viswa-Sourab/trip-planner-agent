# Phase 10: LangSmith trace review

Project: `trip-planner-agent` (manual conversations). Automated test scripts trace to
`trip-planner-agent-tests` instead. Times are IST, as shown in LangSmith.

> These links only open for someone signed in to this LangSmith account. For the public
> README, use screenshots (saved in `docs/screenshots/`) or LangSmith's "Share" public links.

## Traces from the 5 guide queries (11 Oct 2026, before the fix)

| Time | Run | Tags | Message | Trace |
|---|---|---|---|---|
| 15:00 | turn 1 | ask_user | plan a trip | [open](https://smith.langchain.com/o/03b134de-25c3-46a8-b69f-a5d1396f49c7/projects/p/d5194971-ac33-444c-ab2a-515d346678ad/r/01a12a4c-3b0c-7cc3-aad8-6eb865ca2368) |
| 15:01 | turn 1 | plan | hyderabad to goa from 12 Nov to 15 Nov, 2 people, budget 100000 | [open](https://smith.langchain.com/o/03b134de-25c3-46a8-b69f-a5d1396f49c7/projects/p/d5194971-ac33-444c-ab2a-515d346678ad/r/01a12a4d-5b90-7863-8c97-02d4bd5316eb) |
| 15:03 | turn 1 | plan, retry | hyderabad to singapore from 10 Nov for 4 days, 2 people, budget 80000 | [open](https://smith.langchain.com/o/03b134de-25c3-46a8-b69f-a5d1396f49c7/projects/p/d5194971-ac33-444c-ab2a-515d346678ad/r/01a12a4f-0bfd-74d0-83e5-7820a072c17a) |
| 15:04 | turn 1 | advisory_refused | mumbai to dubai from 14 Nov for 3 days, just me | [open](https://smith.langchain.com/o/03b134de-25c3-46a8-b69f-a5d1396f49c7/projects/p/d5194971-ac33-444c-ab2a-515d346678ad/r/01a12a50-8f0a-7752-875a-deff1837c62d) |

**Multi-turn conversation** (one thread, session `fe7c6d55-385c-4f91-aaa4-c4c1d072f35e`;
open the **Threads** tab in LangSmith to see all 5 turns together):

| Time | Run | Tags | Message | Trace |
|---|---|---|---|---|
| 15:06 | turn 1 | ask_user | singapore trip | [open](https://smith.langchain.com/o/03b134de-25c3-46a8-b69f-a5d1396f49c7/projects/p/d5194971-ac33-444c-ab2a-515d346678ad/r/01a12a51-eeed-7892-8005-8fa448984b77) |
| 15:06 | turn 2 | ask_user | from delhi | [open](https://smith.langchain.com/o/03b134de-25c3-46a8-b69f-a5d1396f49c7/projects/p/d5194971-ac33-444c-ab2a-515d346678ad/r/01a12a52-1a41-7e51-b7ad-9c40d8e8a077) |
| 15:06 | turn 3 | ask_user | 2 of us | [open](https://smith.langchain.com/o/03b134de-25c3-46a8-b69f-a5d1396f49c7/projects/p/d5194971-ac33-444c-ab2a-515d346678ad/r/01a12a52-476f-7ed2-a6c1-07cc5794bd37) |
| 15:07 | turn 4 | plan | starting 10 nov for 4 days | [open](https://smith.langchain.com/o/03b134de-25c3-46a8-b69f-a5d1396f49c7/projects/p/d5194971-ac33-444c-ab2a-515d346678ad/r/01a12a52-b758-7982-937e-09cefe6c558d) |
| 15:07 | turn 5 | plan | make it cheaper | [open](https://smith.langchain.com/o/03b134de-25c3-46a8-b69f-a5d1396f49c7/projects/p/d5194971-ac33-444c-ab2a-515d346678ad/r/01a12a53-5973-74b0-9dc1-3209af340c29) |

## Problem found in the traces

- In every plan, the `itinerary` step (gpt-6.1-sol) was the slowest step: 17.7-19.3s,
  70-87% of total time, and 77% of all LLM cost.
- It wrote ~1,300 output tokens per plan, mostly copying tables and numbers Python already had
  (flights, hotel, cost breakdown, destination facts). That also left amounts unformatted
  ("INR 18139") and was a faithfulness risk.

**Fix:** Python renders the summary, flights and hotel, costs, budget status and facts
(`src/plan_render.py`). The LLM only writes the day-by-day activities as structured data and is
never given prices.

## Before vs after (same queries, same project)

| Query | | Total time | Cost | Itinerary step | Itinerary output | Trace |
|---|---|---|---|---|---|---|
| Goa, budget 1,00,000 | Before (15:01) | 25.2s | $0.0217 | 17.7s | 1,293 tokens | [open](https://smith.langchain.com/o/03b134de-25c3-46a8-b69f-a5d1396f49c7/projects/p/d5194971-ac33-444c-ab2a-515d346678ad/r/01a12a4d-5b90-7863-8c97-02d4bd5316eb) |
| | After (17:14) | 14.4s (-43%) | $0.0103 (-53%) | 6.2s | 334 tokens | [open](https://smith.langchain.com/o/03b134de-25c3-46a8-b69f-a5d1396f49c7/projects/p/d5194971-ac33-444c-ab2a-515d346678ad/r/01a12ac7-84d7-79a2-b21f-81e601c13d43) |
| Singapore, budget 80,000 (retry) | Before (15:03) | 27.3s | $0.0217 | 19.3s | 1,350 tokens | [open](https://smith.langchain.com/o/03b134de-25c3-46a8-b69f-a5d1396f49c7/projects/p/d5194971-ac33-444c-ab2a-515d346678ad/r/01a12a4f-0bfd-74d0-83e5-7820a072c17a) |
| | After (17:14) | 14.9s (-45%) | $0.0100 (-54%) | 6.0s | 280 tokens | [open](https://smith.langchain.com/o/03b134de-25c3-46a8-b69f-a5d1396f49c7/projects/p/d5194971-ac33-444c-ab2a-515d346678ad/r/01a12ac7-bd0f-7843-ba21-72765c5e2319) |

Bookings were identical before and after (Goa INR 56,716; Singapore INR 1,40,336 then
INR 85,716 after the retry): only how the plan is written changed.

## Screenshots (`docs/screenshots/`)

**Guide requirements:** normal run, retry loop firing, run that ended at `ask_user`.

| File | Trace | Shows |
|---|---|---|
| `ask_user.png` | 15:00 plan a trip | tree ending at `check_missing` -> `ask_user`, tag `ask_user` |
| `ask_user_thread.png` | 15:00 plan a trip | same run in Thread view, with the run-name and tag filters |
| `before_goa_itinerary.png` | 15:01 Goa (before) | booking tools, **itinerary 17.67s**, 3,083 tokens |
| `before_retry_overview.png` | 15:03 Singapore (before) | input, bookings: standard INR 140,336 -> budget INR 85,716 |
| `before_retry_path.png` | 15:03 Singapore (before) | path with `booking` -> `budget_check` twice |
| `before_retry_tags.png` | 15:03 Singapore (before) | tags `plan, retry`, session metadata |
| `before_retry_itinerary.png` | 15:03 Singapore (before) | second booking + budget_check, **itinerary 19.30s**, 3,047 tokens |
| `before_retry_attributes.png` | 15:03 Singapore (before) | runtime attributes (library versions); not needed for the README |
| `after_goa_overview.png` | 17:14 Goa (after) | input, booking INR 56,716 |
| `after_goa_path.png` | 17:14 Goa (after) | full node path |
| `after_goa_tags.png` | 17:14 Goa (after) | tag `plan`, session metadata |
| `after_retry_overview.png` | 17:14 Singapore (after) | input, bookings standard -> budget |
| `after_retry_path.png` | 17:14 Singapore (after) | path with the retry loop |
| `after_retry_tags.png` | 17:14 Singapore (after) | tags `plan, retry` |
| `after_retry_itinerary.png` | 17:14 Singapore (after) | booking tools, **itinerary 6.00s**, 1,381 tokens |

**Best pair for the README:** `before_retry_itinerary.png` vs `after_retry_itinerary.png`, the same
Singapore query with itinerary **19.30s -> 6.00s**. Not captured (optional): the Goa after itinerary
step and the 5-turn thread (session `fe7c6d55`).

## Re-checking the numbers

```bash
python3 src/trace_report.py --hours 24     # path, LLM calls, time, tokens, cost per run
```
