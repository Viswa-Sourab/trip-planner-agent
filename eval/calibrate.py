"""Calibrate the faithfulness judge against your own ratings.

1. python3 eval/calibrate.py make     -> writes eval/calibration.md from the latest run
2. Open eval/calibration.md and, for each case, write pass or fail after "Your rating:"
   (the judge's verdict is hidden so it can't influence you)
3. python3 eval/calibrate.py score    -> agreement rate, disagreements, and a note in results.md
"""

import json
import re
import sys
from datetime import datetime
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(EVAL_DIR.parent / "src"))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(EVAL_DIR.parent / ".env")  # evaluators.py creates the judge model on import

from evaluators import JUDGE_PROMPT, judge_inputs  # noqa: E402

RUNS_DIR = EVAL_DIR / "runs"
SHEET = EVAL_DIR / "calibration.md"
RESULTS_MD = EVAL_DIR / "results.md"
SAMPLE_SIZE = 10
_RATING_RE = re.compile(r"^### \d+\. `(?P<id>[^`]+)`.*?^Your rating:[ \t]*(?P<rating>\w*)",
                        re.MULTILINE | re.DOTALL)


def latest_run() -> dict:
    """The most recent eval/runs/*.json."""
    runs = sorted(RUNS_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime)
    if not runs:
        sys.exit("No runs yet. Run: python3 eval/run_eval.py")
    return json.loads(runs[-1].read_text())


def make() -> None:
    """Write the rating sheet: rubric, then each judged case with its data and answer."""
    run = latest_run()
    judged = [r for r in run["rows"] if "faithfulness" in r["scores"]][:SAMPLE_SIZE]
    rubric = JUDGE_PROMPT.split("USER MESSAGES:")[0].strip()
    parts = [f"# Judge calibration ({run['experiment']})", "",
             "Rate each answer yourself using the same rubric the judge uses. After **Your rating:** "
             "write `pass` (faithful) or `fail`. Then run `python3 eval/calibrate.py score`.", "",
             "<details><summary>Rubric</summary>", "", rubric, "", "</details>", ""]
    for i, row in enumerate(judged, 1):
        data = judge_inputs(row["outputs"])
        parts += [f"### {i}. `{row['id']}` ({row['route']})", "",
                  "**User:** " + " / ".join(row["messages"]), "",
                  "<details><summary>Source text</summary>", "", "```", data["source"], "```", "</details>", ""]
        if data["tools"] != "(none)":
            parts += ["<details><summary>Tool data</summary>", "", "```json", data["tools"], "```",
                      "</details>", ""]
        parts += ["**Answer to check:**", "", data["answer"], "", "Your rating: ", "", "---", ""]
    SHEET.write_text("\n".join(parts))
    print(f"Wrote {SHEET.relative_to(EVAL_DIR.parent)} with {len(judged)} cases. "
          "Fill in 'Your rating:' for each, then run: python3 eval/calibrate.py score")


def score() -> None:
    """Compare your ratings with the judge's verdicts and record the agreement rate."""
    run = latest_run()
    judge = {r["id"]: r["scores"]["faithfulness"] for r in run["rows"] if "faithfulness" in r["scores"]}
    ratings = {m["id"]: m["rating"].lower() for m in _RATING_RE.finditer(SHEET.read_text())}
    rated = {cid: r for cid, r in ratings.items() if r in ("pass", "fail")}
    if missing := [cid for cid, r in ratings.items() if r not in ("pass", "fail")]:
        print(f"Not rated yet (write pass or fail): {', '.join(missing)}")
    if not rated:
        return
    agree = [cid for cid, r in rated.items() if (r == "pass") == bool(judge[cid]["score"])]
    rate = len(agree) / len(rated)
    print(f"Agreement: {len(agree)}/{len(rated)} ({rate:.0%})")
    lines = [f"\n### Judge calibration {datetime.now():%Y-%m-%d} ({run['experiment']})", "",
             f"Human vs LLM judge agreement on faithfulness: **{len(agree)}/{len(rated)} ({rate:.0%})**"]
    for cid in rated:
        if cid not in agree:
            verdict = "pass" if judge[cid]["score"] else "fail"
            line = f"- `{cid}`: you said {rated[cid]}, judge said {verdict}: {judge[cid]['comment']}"
            print("  Disagreement " + line[2:])
            lines.append(line)
    with RESULTS_MD.open("a") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Recorded in {RESULTS_MD.relative_to(EVAL_DIR.parent)}")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("make", "score"):
        sys.exit(__doc__)
    make() if sys.argv[1] == "make" else score()
