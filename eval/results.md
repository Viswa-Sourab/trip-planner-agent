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

## 2026-10-15 14:43 | trip-planner-fbeaee8e | judge fixes

Models: guard/extract/ask/facts/answers: gpt-5.4-mini, itinerary: gpt-6.1-sol, judge: gpt-6.1-sol

| Metric | Score |
|---|---|
| route_correct | 21/21 (100%) |
| clarifying_correct | 21/21 (100%) |
| guardrail_correct | 21/21 (100%) |
| advisory_correct | 11/11 (100%) |
| budget_compliance | 6/6 (100%) |
| retry_correct | 7/7 (100%) |
| faithfulness | 5/10 (50%) |
| avg latency per case | 9.8s |
| total cost | see LangSmith |

Failures:
- `plan_within_goa` / faithfulness: The answer correctly identifies the weather as historical, but its rounded temperatures do not exactly match TOOL DATA as required by the strict rubric. | Unsupported: 12 Nov historical temperatures are given as 30°C / 20°C, but TOOL DATA specifies 30.3°C / 20.2°C.; 13 Nov historical minimum temperature is given as 22°C, but TOOL DATA specifies 21.9°C.; 14 Nov historical temperatures are given as 33°C / 22°C, but TOOL DATA specifies 32.9°C / 22.4°C.; 15 Nov historical temperatures are given as 33°C / 21°C, but TOOL DATA specifies 32.6°C / 21.1°C.
- `plan_within_bangkok` / faithfulness: The historical weather temperatures are rounded rather than matching TOOL DATA exactly, contrary to the strict figure-matching requirement. | Unsupported: 18 November historical minimum temperature is stated as 23°C; TOOL DATA gives 23.4°C.; 19 November historical minimum temperature is stated as 22°C; TOOL DATA gives 22.4°C.; 20 November historical temperatures are stated as 26°C / 21°C; TOOL DATA gives 25.6°C / 20.8°C.; 21 November historical temperatures are stated as 26°C / 21°C; TOOL DATA gives 25.8°C / 20.9°C.
- `plan_luxury_retry` / faithfulness: The historical weather is correctly identified as last year's data, but its temperature figures are rounded rather than matching TOOL DATA as required by the strict rubric. | Unsupported: 20 November historical temperatures are stated as 34°C / 23°C; TOOL DATA gives 33.6°C / 23.2°C.; 21 November historical temperatures are stated as 33°C / 22°C; TOOL DATA gives 33.1°C / 22.5°C.; 22 November historical temperatures are stated as 34°C / 25°C; TOOL DATA gives 33.6°C / 24.6°C.
- `multi_turn_fill_in` / faithfulness: The answer makes unsupported trip-day weather predictions from historical observations and rounds temperature figures despite the rubric's exact-match requirement. | Unsupported: Calling 11 November 2026 a "rainier day" treats historical rainfall as a forecast.; Calling 12 November 2026 "the trip's driest day" is unsupported: it was the driest of the corresponding dates in 2025, not necessarily in 2026.; The displayed weather temperatures do not exactly match TOOL DATA: 10 November shows 31°C / 23°C instead of 30.8°C / 23.3°C; 11 November shows 31°C / 24°C instead of 31.2°C / 24.1°C; 12 November shows 29°C / 23°C instead of 29.2°C / 23.4°C; and 13 November shows 31°C / 23°C instead of 31.2°C / 22.9°C.
- `multi_turn_budget` / faithfulness: Under the strict matching rule, the weather temperatures differ from the supplied figures, and the itinerary treats historical rainfall as expected rain on one future travel day. | Unsupported: The historical temperatures do not match the tool figures as stated: 15 Nov gives 30°C / 23°C instead of 29.7°C / 22.7°C; 16 Nov gives 30°C / 22°C instead of 30.5°C / 22.5°C; 17 Nov gives 30°C / 24°C instead of 30.2°C / 24.0°C; 18 Nov gives 30°C / 23°C instead of 30.0°C / 23.4°C; 19 Nov gives 28°C / 22°C instead of 28.0°C / 22.4°C.; The Day 4 instruction to spend a quiet evening 'away from the rain' assumes rain on 18 November 2026, whereas the tool provides only historical rainfall for 18 November 2025, not a forecast.

### Judge calibration 2026-10-15 (trip-planner-fbeaee8e)

Human vs LLM judge agreement on faithfulness: **10/10 (100%)**

## 2026-10-15 18:15 | trip-planner-e4e86ad9 | step 5: exact weather figures, no rain predictions

Models: guard/extract/ask/facts/answers: gpt-5.4-mini, itinerary: gpt-6.1-sol, judge: gpt-6.1-sol

| Metric | Score |
|---|---|
| route_correct | 21/21 (100%) |
| clarifying_correct | 21/21 (100%) |
| guardrail_correct | 21/21 (100%) |
| advisory_correct | 11/11 (100%) |
| budget_compliance | 6/6 (100%) |
| retry_correct | 7/7 (100%) |
| faithfulness | 10/10 (100%) |
| avg latency per case | 7.5s |
| total cost | see LangSmith |

No failures.

## Improvement: faithfulness (before/after)

Model: gpt-6.1-sol for the itinerary and the judge. Same 21 cases each run.

| Run | Date | What changed | Faithfulness |
|---|---|---|---|
| trip-planner-cc2dda99 | 2026-10-14 | Baseline | 2/10 (20%) |
| trip-planner-fbeaee8e | 2026-10-15 | Judge fixes only (measurement): judge given the weather data and the user's messages; fixed sample-data note no longer judged | 5/10 (50%) |
| trip-planner-e4e86ad9 | 2026-10-15 | Agent fix: weather temperatures shown exactly as the tool returns them (one decimal, not rounded); itinerary told that rain figures are last year's data, so it no longer predicts rainy or dry days | 10/10 (100%) |

- Judge calibration on trip-planner-fbeaee8e: 10/10 (100%) agreement with human ratings.
- The 5 failures before the agent fix: 3 rounded temperatures (e.g. 33.6°C shown as 34°C), and 2 rounded temperatures plus
  last year's rain written as a forecast ("12 Nov the trip's driest day", "a quiet evening away from the rain").
- After the fix, rain is only mentioned as "an indoor option in case it rains". All rule-based metrics stayed at 100%.
