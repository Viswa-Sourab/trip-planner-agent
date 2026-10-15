"""Run the evaluation: sync eval/dataset.json to LangSmith, run every case through the agent,
score it with evaluators.py, print a summary and record the results.

Run: python3 eval/run_eval.py --note "baseline"
     python3 eval/run_eval.py --only offtopic_math plan_within_goa      (a few cases, quick check)

Each run becomes a LangSmith Experiment (Datasets & Experiments -> trip-planner-eval), is saved
to eval/runs/<experiment>.json (used by calibrate.py) and appended to eval/results.md.
"""

import argparse
import json
import sys
import time
import warnings
from datetime import datetime
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
ROOT = EVAL_DIR.parent
sys.path.insert(0, str(ROOT / "src"))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")
warnings.filterwarnings("ignore", category=DeprecationWarning)  # list_runs, see trace_report.py

from langsmith import Client, evaluate  # noqa: E402

from evaluators import ALL_EVALUATORS, JUDGE_MODEL, METRICS  # noqa: E402
from main import chat_turn, new_session  # noqa: E402

DATASET_NAME = "trip-planner-eval"
RUNS_DIR = EVAL_DIR / "runs"
RESULTS_MD = EVAL_DIR / "results.md"
MODELS = {"guard/extract/ask/facts/answers": "gpt-5.4-mini", "itinerary": "gpt-6.1-sol", "judge": JUDGE_MODEL}


def route_of(path: list[str]) -> str:
    """Name the route a turn took, from the nodes that ran."""
    if path == ["guard"]:
        return "blocked"
    for node, route in [("answer_question", "question"), ("ask_user", "ask_user"),
                        ("refuse", "advisory_refused"), ("itinerary", "plan")]:
        if node in path:
            return route
    if path and path[-1] == "flight_check":
        return "no_flights"
    return "other"


def run_conversation(inputs: dict) -> dict:
    """The system under test: every message goes through the same chat_turn() as main.py."""
    state, session, paths, result = {}, new_session(), [], {}
    for message in inputs["messages"]:
        result = chat_turn(state, message, session=session)
        paths.append(result["path"])
    route = route_of(paths[-1])
    is_plan = route == "plan"
    return {
        "user_messages": inputs["messages"],
        "reply": result.get("reply"),
        "route": route,
        "path": paths[-1],
        "all_paths": paths,
        "scope": state.get("scope"),
        "booking_attempts": result.get("booking_attempts", []),
        "total_cost": state.get("total_cost") if is_plan else None,
        "flights": state.get("flights") if is_plan else None,
        "hotels": state.get("hotels") if is_plan else None,
        "weather": state.get("weather") if is_plan else None,
        "facts_context": state.get("facts_context") if is_plan else None,
        "answer_context": state.get("answer_context") if route == "question" else None,
    }


def sync_dataset(client: Client, cases: list[dict]) -> None:
    """Make the LangSmith dataset match dataset.json: create, update or delete examples by case id."""
    if not client.has_dataset(dataset_name=DATASET_NAME):
        client.create_dataset(DATASET_NAME, description="Trip planner agent evaluation cases (eval/dataset.json)")
    existing = {(ex.metadata or {}).get("case_id"): ex for ex in client.list_examples(dataset_name=DATASET_NAME)}
    to_create = []
    for case in cases:
        inputs, outputs = {"messages": case["messages"]}, case["expected"]
        metadata = {"case_id": case["id"], "category": case["category"], "notes": case.get("notes", "")}
        ex = existing.pop(case["id"], None)
        if ex is None:
            to_create.append({"inputs": inputs, "outputs": outputs, "metadata": metadata})
        elif ex.inputs != inputs or ex.outputs != outputs or \
                {k: (ex.metadata or {}).get(k) for k in metadata} != metadata:
            client.update_example(ex.id, inputs=inputs, outputs=outputs, metadata=metadata)
    if to_create:
        client.create_examples(dataset_name=DATASET_NAME, examples=to_create)
    if existing:  # cases removed from dataset.json
        client.delete_examples([ex.id for ex in existing.values()])
    print(f"Dataset '{DATASET_NAME}': {len(cases)} cases ({len(to_create)} new, {len(existing)} removed)")


def experiment_cost(client: Client, experiment: str) -> tuple:
    """(total tokens, total $) for the experiment's runs. LangSmith computes these a little after the run."""
    for _ in range(6):
        roots = list(client.list_runs(project_name=experiment, is_root=True))
        if roots and all(r.total_cost is not None for r in roots):
            return sum(r.total_tokens or 0 for r in roots), sum(float(r.total_cost or 0) for r in roots)
        time.sleep(10)
    return None, None


def summarise(rows: list[dict]) -> dict:
    """Per metric: passes / applicable cases."""
    summary = {}
    for metric in METRICS:
        scored = [r["scores"][metric]["score"] for r in rows if metric in r["scores"]]
        summary[metric] = {"passed": sum(scored), "total": len(scored)}
    return summary


def print_report(rows: list[dict], summary: dict, latency: float, tokens, cost) -> None:
    """Per-case grid, failures with reasons, and the metric table."""
    short = {m: m.split("_")[0][:6] for m in METRICS}
    print(f"\n{'case':<30}{'route':<20}" + "".join(f"{short[m]:>8}" for m in METRICS))
    for r in rows:
        cells = "".join(f"{('-' if m not in r['scores'] else 'ok' if r['scores'][m]['score'] else 'FAIL'):>8}"
                        for m in METRICS)
        print(f"{r['id']:<30}{r['route']:<20}{cells}")
    failures = [(r["id"], m, s["comment"]) for r in rows for m, s in r["scores"].items() if not s["score"]]
    if failures:
        print("\nFailures:")
        for case_id, metric, comment in failures:
            print(f"  {case_id} / {metric}: {comment}")
    print(f"\n{'Metric':<22}{'Score':>12}")
    for metric, s in summary.items():
        pct = f"{s['passed'] / s['total']:.0%}" if s["total"] else "n/a"
        print(f"{metric:<22}{s['passed']:>4}/{s['total']:<3}{pct:>5}")
    print(f"\nAvg latency per case: {latency:.1f}s | tokens: {tokens or 'n/a'} | "
          f"cost: {'$%.4f' % cost if cost is not None else 'n/a (see LangSmith)'}")


def record(experiment: str, note: str, rows: list[dict], summary: dict, latency: float, tokens, cost) -> Path:
    """Save the full run (for calibration) and append a results table to eval/results.md."""
    RUNS_DIR.mkdir(exist_ok=True)
    run_file = RUNS_DIR / f"{experiment}.json"
    run_file.write_text(json.dumps({"experiment": experiment, "note": note, "models": MODELS,
                                    "date": datetime.now().isoformat(timespec="minutes"),
                                    "summary": summary, "rows": rows}, indent=1, ensure_ascii=False))
    lines = [f"\n## {datetime.now():%Y-%m-%d %H:%M} | {experiment}" + (f" | {note}" if note else ""),
             "", "Models: " + ", ".join(f"{k}: {v}" for k, v in MODELS.items()), "",
             "| Metric | Score |", "|---|---|"]
    for metric, s in summary.items():
        pct = f" ({s['passed'] / s['total']:.0%})" if s["total"] else ""
        lines.append(f"| {metric} | {s['passed']}/{s['total']}{pct} |")
    lines.append(f"| avg latency per case | {latency:.1f}s |")
    lines.append(f"| total cost | {'$%.4f' % cost if cost is not None else 'see LangSmith'} |")
    failures = [f"- `{r['id']}` / {m}: {s['comment']}" for r in rows for m, s in r["scores"].items()
                if not s["score"]]
    lines += ["", "Failures:" if failures else "No failures.", *failures]
    if not RESULTS_MD.exists():
        RESULTS_MD.write_text("# Evaluation results\n\nOne section per run of `eval/run_eval.py`.\n")
    with RESULTS_MD.open("a") as f:
        f.write("\n".join(lines) + "\n")
    return run_file


def main() -> None:
    """Sync the dataset, run the experiment, then report and record it."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", nargs="*", help="run only these case ids")
    parser.add_argument("--note", default="", help="what changed in this run, e.g. 'baseline'")
    args = parser.parse_args()

    cases = json.loads((EVAL_DIR / "dataset.json").read_text())
    client = Client()
    sync_dataset(client, cases)
    examples = list(client.list_examples(dataset_name=DATASET_NAME))
    if args.only:
        examples = [ex for ex in examples if ex.metadata.get("case_id") in set(args.only)]
    print(f"Running {len(examples)} cases (4 at a time)...")

    results = evaluate(run_conversation, data=examples, evaluators=ALL_EVALUATORS,
                       experiment_prefix="trip-planner", description=args.note,
                       metadata={"note": args.note, **MODELS}, max_concurrency=4, client=client)

    rows = []
    for item in results:
        run, example = item["run"], item["example"]
        outputs = run.outputs or {}
        scores = {e.key: {"score": e.score, "comment": e.comment}
                  for e in item["evaluation_results"]["results"] if e.score is not None}
        rows.append({"id": example.metadata.get("case_id"), "messages": example.inputs["messages"],
                     "expected": example.outputs, "route": outputs.get("route", f"ERROR: {run.error}"),
                     "latency_s": (run.end_time - run.start_time).total_seconds() if run.end_time else None,
                     "scores": scores, "outputs": outputs})
    rows.sort(key=lambda r: [c["id"] for c in cases].index(r["id"]))

    summary = summarise(rows)
    latencies = [r["latency_s"] for r in rows if r["latency_s"]]
    latency = sum(latencies) / len(latencies) if latencies else 0.0
    print("\nWaiting for LangSmith to compute token cost...")
    tokens, cost = experiment_cost(client, results.experiment_name)
    print_report(rows, summary, latency, tokens, cost)
    run_file = record(results.experiment_name, args.note, rows, summary, latency, tokens, cost)
    print(f"\nSaved {run_file.relative_to(ROOT)} and appended to {RESULTS_MD.relative_to(ROOT)}")
    print(f"LangSmith: Datasets & Experiments -> {DATASET_NAME} -> {results.experiment_name}")


if __name__ == "__main__":
    main()
