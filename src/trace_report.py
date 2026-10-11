"""Read-only report on recent agent runs from LangSmith: path, LLM calls, time, tokens, cost.

Run: python3 src/trace_report.py                 (last 24 hours, main project)
     python3 src/trace_report.py --hours 3 --limit 10
     python3 src/trace_report.py --project trip-planner-agent-tests

Nothing is changed in LangSmith; this only reads runs.
"""

import argparse
import os
import warnings
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv
from langsmith import Client

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
# list_runs() is deprecated in favour of client.runs.query() (removal after 31 Jan 2027).
# It is kept here because it returns the familiar Run objects; migrate before that date.
warnings.filterwarnings("ignore", category=DeprecationWarning)


def _secs(run) -> float:
    """Run duration in seconds (0 if it hasn't finished)."""
    return (run.end_time - run.start_time).total_seconds() if run.end_time else 0.0


def _model(run) -> str:
    """Model name recorded on an LLM run."""
    return (run.extra or {}).get("metadata", {}).get("ls_model_name") or run.name


def analyse(client: Client, project: str, root) -> dict:
    """Pull one trace and summarise it: node path, node timings and LLM usage."""
    runs = list(client.list_runs(project_name=project, trace_id=root.trace_id))
    graph = next((r for r in runs if r.name == "LangGraph"), None)
    nodes = sorted((r for r in runs if graph and r.parent_run_id == graph.id), key=lambda r: r.start_time)
    llms = [r for r in runs if r.run_type == "llm"]
    return {
        "time": root.start_time.replace(tzinfo=timezone.utc).astimezone(),  # local time, as LangSmith shows

        "name": root.name,
        "session": ((root.extra or {}).get("metadata", {}).get("session_id") or "")[:6],
        "message": (root.inputs or {}).get("message", ""),
        "tags": root.tags or [],
        "path": [n.name for n in nodes],
        "node_secs": [(n.name, _secs(n)) for n in nodes],
        "llm_calls": [(_model(r), _secs(r), r.total_tokens or 0, float(r.total_cost or 0)) for r in llms],
        "secs": _secs(root),
        "tokens": root.total_tokens or 0,
        "cost": float(root.total_cost or 0),
    }


def main() -> None:
    """Print one block per run, then where time and money go overall."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", default=os.getenv("LANGSMITH_PROJECT", "trip-planner-agent"))
    parser.add_argument("--hours", type=float, default=24, help="look back this many hours (default 24)")
    parser.add_argument("--limit", type=int, default=20, help="max runs to show (default 20)")
    args = parser.parse_args()

    client = Client()
    since = datetime.now(timezone.utc) - timedelta(hours=args.hours)
    roots = [r for r in client.list_runs(project_name=args.project, is_root=True, start_time=since, limit=args.limit)
             if r.name.startswith("trip-planner")]
    if not roots:
        print(f"No 'trip-planner' runs in '{args.project}' in the last {args.hours:g} hours.")
        return
    traces = [analyse(client, args.project, r) for r in sorted(roots, key=lambda r: r.start_time)]

    print(f"Project: {args.project}   runs: {len(traces)} (last {args.hours:g}h)\n")
    for t in traces:
        slowest = max(t["node_secs"], key=lambda n: n[1], default=("-", 0))
        share = f"{slowest[1] / t['secs']:.0%}" if t["secs"] else "-"
        print(f"{t['time']:%d %b %H:%M}  {t['name']:<22} session {t['session']}  [{', '.join(t['tags'])}]")
        print(f"   You:    {t['message'][:90]}")
        print(f"   Path:   {' -> '.join(t['path']) or '(none)'}")
        print(f"   Totals: {t['secs']:.1f}s  |  {len(t['llm_calls'])} LLM calls  |  {t['tokens']:,} tokens  |  "
              f"${t['cost']:.4f}  |  slowest step: {slowest[0]} {slowest[1]:.1f}s ({share})\n")

    # Where does the time and money go, by route and by model?
    by_tag = defaultdict(list)
    for t in traces:
        by_tag[t["tags"][0] if t["tags"] else "untagged"].append(t)
    print("Average per route")
    print(f"   {'route':<18}{'runs':>5}{'time':>9}{'LLM calls':>11}{'tokens':>9}{'cost':>10}")
    for tag, ts in sorted(by_tag.items(), key=lambda kv: -sum(t["secs"] for t in kv[1])):
        n = len(ts)
        print(f"   {tag:<18}{n:>5}{sum(t['secs'] for t in ts) / n:>8.1f}s"
              f"{sum(len(t['llm_calls']) for t in ts) / n:>11.1f}{sum(t['tokens'] for t in ts) / n:>9,.0f}"
              f"{sum(t['cost'] for t in ts) / n:>10.4f}")

    by_model = defaultdict(lambda: [0, 0.0, 0, 0.0])
    for t in traces:
        for model, secs, tokens, cost in t["llm_calls"]:
            row = by_model[model]
            row[0] += 1; row[1] += secs; row[2] += tokens; row[3] += cost
    total_secs = sum(t["secs"] for t in traces) or 1
    total_cost = sum(t["cost"] for t in traces) or 1
    print("\nLLM usage by model (share of all run time and cost)")
    print(f"   {'model':<16}{'calls':>6}{'time':>9}{'% time':>8}{'tokens':>9}{'cost':>10}{'% cost':>8}")
    for model, (calls, secs, tokens, cost) in sorted(by_model.items(), key=lambda kv: -kv[1][3]):
        print(f"   {model:<16}{calls:>6}{secs:>8.1f}s{secs / total_secs:>8.0%}{tokens:>9,}{cost:>10.4f}"
              f"{cost / total_cost:>8.0%}")
    print(f"\nTotal: {total_secs:.1f}s, ${sum(t['cost'] for t in traces):.4f} across {len(traces)} runs")


if __name__ == "__main__":
    main()
