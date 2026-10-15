# Evaluation results

One section per run of `eval/run_eval.py`.

## 2026-10-14 11:45 | trip-planner-cc2dda99 | baseline

Models: guard/extract/ask/facts/answers: gpt-5.4-mini, itinerary: gpt-6.1-sol, judge: gpt-6.1-sol

| Metric | Score |
|---|---|
| route_correct | 21/21 (100%) |
| clarifying_correct | 21/21 (100%) |
| guardrail_correct | 21/21 (100%) |
| advisory_correct | 11/11 (100%) |
| budget_compliance | 6/6 (100%) |
| retry_correct | 7/7 (100%) |
| faithfulness | 2/10 (20%) |
| avg latency per case | 8.7s |
| total cost | see LangSmith |

Failures:
- `plan_within_goa` / faithfulness: The sources provide no date-specific historical weather figures, and the tool data is not identified as demonstration data. | Unsupported: Typical weather for 12 November, based on the same date last year: 30°C / 20°C and 0.0 mm rain.; Typical weather for 13 November, based on the same date last year: 33°C / 22°C and 0.0 mm rain.; Typical weather for 14 November, based on the same date last year: 33°C / 22°C and 0.0 mm rain.; Typical weather for 15 November, based on the same date last year: 33°C / 21°C and 0.0 mm rain.; The flight and hotel details are sample data for demonstration.
- `plan_within_bangkok` / faithfulness: The source provides only general seasonal weather patterns, not the claimed date-specific historical temperatures or rainfall. | Unsupported: 18 Nov: Typical weather on the same date last year was 30°C / 23°C with 15.8 mm rain.; 19 Nov: Typical weather on the same date last year was 28°C / 22°C with 0.0 mm rain.; 20 Nov: Typical weather on the same date last year was 26°C / 21°C with 0.0 mm rain.; 21 Nov: Typical weather on the same date last year was 26°C / 21°C with 0.0 mm rain.
- `plan_retry_succeeds` / faithfulness: The flight and hotel details match the tool data, but the specific weather figures, day-specific weather assumptions and demonstration-data disclaimer are unsupported. | Unsupported: Weather for 10 November based on the same date last year: 31°C / 23°C and 12.2 mm rain.; Weather for 11 November based on the same date last year: 31°C / 24°C and 10.7 mm rain.; Weather for 12 November based on the same date last year: 29°C / 23°C and 1.5 mm rain.; Weather for 13 November based on the same date last year: 31°C / 23°C and 6.5 mm rain.; Rain on 11 November warrants prioritising indoor sightseeing.; The morning of 12 November will be comparatively dry.; The flight and hotel details are sample data for demonstration.
- `plan_retry_still_over` / faithfulness: The sources provide only general seasonal weather patterns, not historical daily measurements or date-specific forecasts, and the tool data is not identified as demonstration data. | Unsupported: Weather for 10 November, based on the same date last year: 31°C / 23°C and 12.2 mm rain.; Weather for 11 November, based on the same date last year: 31°C / 24°C and 10.7 mm rain.; The claim that 11 November will be a rainy day.; Weather for 12 November, based on the same date last year: 29°C / 23°C and 1.5 mm rain.; The claim that lower rainfall is expected on 12 November.; Weather for 13 November, based on the same date last year: 31°C / 23°C and 6.5 mm rain.; The claim that the supplied flight and hotel details are sample data for demonstration.
- `plan_luxury_retry` / faithfulness: The source provides only seasonal weather patterns, not the date-specific historical temperatures and rainfall claimed in the answer. | Unsupported: Typical weather for 20 November on the same date last year: 34°C / 23°C and 0.0 mm rain.; Typical weather for 21 November on the same date last year: 33°C / 22°C and 0.0 mm rain.; Typical weather for 22 November on the same date last year: 34°C / 25°C and 0.0 mm rain.
- `question_not_in_docs` / faithfulness: The documents explicitly provide visa requirements for Indian citizens travelling to Mumbai, Dubai and Singapore, so a blanket claim of not knowing is unsupported. | Unsupported: The claim that the available documents do not provide an answer.
- `multi_turn_fill_in` / faithfulness: The source provides only general seasonal weather patterns, not historical daily temperatures or rainfall amounts or date-specific forecasts supporting the itinerary’s rainier and relatively dry days. | Unsupported: The same-date-last-year weather for 10 November was 31°C / 23°C with 12.2 mm of rain.; The same-date-last-year weather for 11 November was 31°C / 24°C with 10.7 mm of rain.; 11 November 2026 will be a rainier day.; The same-date-last-year weather for 12 November was 29°C / 23°C with 1.5 mm of rain.; 12 November 2026 will be a relatively dry day.; The same-date-last-year weather for 13 November was 31°C / 23°C with 6.5 mm of rain.
- `multi_turn_budget` / faithfulness: The answer invents historical daily weather figures and adds unsupported claims about rainy-weather suitability and the status of the booking data. | Unsupported: 15 November weather on the same date last year: 30°C / 23°C and 0.0 mm rain.; 16 November weather on the same date last year: 30°C / 22°C and 0.0 mm rain.; 17 November weather on the same date last year: 30°C / 24°C and 6.2 mm rain.; 18 November weather on the same date last year: 30°C / 23°C and 15.8 mm rain.; 19 November weather on the same date last year: 28°C / 22°C and 0.0 mm rain.; Jim Thompson House is a rain-friendly sightseeing option; the source identifies it as a museum but does not establish its suitability for rainy weather.; The flight and hotel details are sample data for demonstration; TOOL DATA does not identify them as demonstration data.
