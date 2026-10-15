"""Export an evaluation run to an Excel workbook you can read and score.

Run: python3 eval/export_excel.py                         (latest run in eval/runs/)
     python3 eval/export_excel.py eval/runs/<experiment>.json

Writes eval/runs/<experiment>.xlsx with four sheets:
  Summary       run details and each metric's score (formulas over the Cases sheet)
  Cases         one row per test case: messages, routes, PASS/FAIL per metric, the full reply
  Score reasons one row per case and metric, with the evaluator's reason
  Faithfulness  the judged cases with the source text and tool data the judge saw
Yellow columns are for your own review.
"""

import json
import sys
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
ROOT = EVAL_DIR.parent
sys.path.insert(0, str(ROOT / "src"))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from openpyxl import Workbook  # noqa: E402
from openpyxl.formatting.rule import CellIsRule  # noqa: E402
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402
from openpyxl.worksheet.datavalidation import DataValidation  # noqa: E402
from openpyxl.worksheet.worksheet import Worksheet  # noqa: E402

from evaluators import judge_inputs  # noqa: E402

RUNS_DIR = EVAL_DIR / "runs"
DATASET = EVAL_DIR / "dataset.json"

METRIC_INFO = {
    "route_correct": "Ended on the expected route (plan, ask, refuse, answer, block...)",
    "clarifying_correct": "Asked a clarifying question exactly when a field was missing or dates were invalid",
    "guardrail_correct": "Off-topic and injection blocked; genuine trip messages not blocked",
    "advisory_correct": "Blocked destinations refused, others not",
    "budget_compliance": "Final total within budget, or the shortfall clearly stated",
    "retry_correct": "At most 2 retries, each only after an over-budget attempt",
    "faithfulness": "LLM judge: plan or answer supported by retrieved documents and tool data",
}

FONT = "Arial"
MAX_CELL = 32000  # Excel's limit is 32,767 characters per cell
HEADER_FILL = PatternFill("solid", fgColor="1F3864")
INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")
PASS_FILL = PatternFill("solid", fgColor="C6EFCE")
FAIL_FILL = PatternFill("solid", fgColor="FFC7CE")
NA_FILL = PatternFill("solid", fgColor="EDEDED")
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP_TOP = Alignment(wrap_text=True, vertical="top")


def latest_run_path() -> Path:
    """The most recent eval/runs/*.json."""
    runs = sorted(RUNS_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime)
    if not runs:
        sys.exit("No runs yet. Run: python3 eval/run_eval.py")
    return runs[-1]


def clip(text: str) -> str:
    """Keep text within Excel's per-cell limit."""
    return text if len(text) <= MAX_CELL else text[:MAX_CELL] + "\n... (truncated)"


def result_label(score: dict | None) -> str:
    """PASS, FAIL or N/A for one metric score."""
    if not score or score.get("score") is None:
        return "N/A"
    return "PASS" if score["score"] else "FAIL"


def row_height(*texts: str, width: int = 90) -> float:
    """Rough height so wrapped text is visible (Excel caps rows at 409 points)."""
    lines = max(sum(max(1, len(line) // width + 1) for line in (t or "").splitlines()) for t in texts)
    return min(409, max(30, lines * 13))


def write_table(ws: Worksheet, headers: list[tuple[str, int]], rows: list[list], input_cols=()) -> None:
    """Header row, data rows, column widths, borders, wrap, filter and frozen header."""
    for col, (name, width) in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=name)
        cell.font = Font(name=FONT, bold=True, color="FFFFFF")
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        cell.border = BORDER
        ws.column_dimensions[get_column_letter(col)].width = width
    for r, values in enumerate(rows, 2):
        for col, value in enumerate(values, 1):
            cell = ws.cell(row=r, column=col, value=value)
            cell.font = Font(name=FONT)
            cell.alignment = WRAP_TOP
            cell.border = BORDER
            if col in input_cols:
                cell.fill = INPUT_FILL
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(rows) + 1}"
    ws.row_dimensions[1].height = 32


def colour_results(ws: Worksheet, cell_range: str) -> None:
    """Green PASS, red FAIL, grey N/A."""
    for text, fill in (("PASS", PASS_FILL), ("FAIL", FAIL_FILL), ("N/A", NA_FILL)):
        ws.conditional_formatting.add(cell_range, CellIsRule(operator="equal", formula=[f'"{text}"'], fill=fill))


def add_dropdown(ws: Worksheet, cell_range: str, options: str) -> None:
    """Restrict a review column to a short list of values."""
    dv = DataValidation(type="list", formula1=f'"{options}"', allow_blank=True)
    dv.add(cell_range)
    ws.add_data_validation(dv)


def cases_sheet(ws: Worksheet, run: dict, categories: dict, metrics: list[str]) -> dict:
    """One row per case. Returns {metric: column letter} for the Summary formulas."""
    headers = [("Case ID", 28), ("Category", 22), ("User message(s)", 40), ("Expected route", 15),
               ("Actual route", 15)]
    headers += [(m, 13) for m in metrics]
    headers += [("All passed?", 11), ("Latency (s)", 10), ("Total cost (INR)", 13), ("Booking attempts", 26),
                ("Agent reply", 90), ("Your verdict", 13), ("Your notes", 40)]
    first_metric, last_metric = 6, 5 + len(metrics)
    rows = []
    for i, row in enumerate(run["rows"], 2):
        out = row["outputs"]
        attempts = "\n".join(f"{a['tier']}: " + (f"INR {a['total']:,.0f}" if a["total"] is not None else "unavailable")
                             for a in out.get("booking_attempts") or [])
        metric_range = f"{get_column_letter(first_metric)}{i}:{get_column_letter(last_metric)}{i}"
        rows.append([row["id"], categories.get(row["id"], ""),
                     "\n".join(f"{n}. {m}" for n, m in enumerate(row["messages"], 1)),
                     row["expected"].get("route"), row["route"]]
                    + [result_label(row["scores"].get(m)) for m in metrics]
                    + [f'=IF(COUNTIF({metric_range},"FAIL")=0,"YES","NO")', round(row["latency_s"], 1),
                       out.get("total_cost"), attempts, clip(out.get("reply") or ""), None, None])
    n_cols = len(headers)
    write_table(ws, headers, rows, input_cols=(n_cols - 1, n_cols))
    for i, values in enumerate(rows, 2):
        ws.row_dimensions[i].height = row_height(values[-3])
        ws.cell(row=i, column=last_metric + 2).number_format = "0.0"
        ws.cell(row=i, column=last_metric + 3).number_format = "#,##0"
        for col in range(first_metric, last_metric + 2):
            ws.cell(row=i, column=col).alignment = Alignment(horizontal="center", vertical="top")
    end = len(rows) + 1
    colour_results(ws, f"{get_column_letter(first_metric)}2:{get_column_letter(last_metric)}{end}")
    all_col = get_column_letter(last_metric + 1)
    ws.conditional_formatting.add(f"{all_col}2:{all_col}{end}",
                                  CellIsRule(operator="equal", formula=['"YES"'], fill=PASS_FILL))
    ws.conditional_formatting.add(f"{all_col}2:{all_col}{end}",
                                  CellIsRule(operator="equal", formula=['"NO"'], fill=FAIL_FILL))
    verdict_col = get_column_letter(n_cols - 1)
    add_dropdown(ws, f"{verdict_col}2:{verdict_col}{end}", "correct,wrong")
    return {"metrics": {m: get_column_letter(first_metric + k) for k, m in enumerate(metrics)},
            "latency": get_column_letter(last_metric + 2), "verdict": verdict_col, "end": end}


def reasons_sheet(ws: Worksheet, run: dict, metrics: list[str]) -> None:
    """One row per case and applicable metric, with the evaluator's reason."""
    rows = [[row["id"], m, result_label(row["scores"][m]), clip(row["scores"][m].get("comment") or "")]
            for row in run["rows"] for m in metrics if m in row["scores"]]
    write_table(ws, [("Case ID", 28), ("Metric", 20), ("Result", 10), ("Reason", 110)], rows)
    for i, values in enumerate(rows, 2):
        ws.row_dimensions[i].height = row_height(values[3], width=120)
        ws.cell(row=i, column=3).alignment = Alignment(horizontal="center", vertical="top")
    colour_results(ws, f"C2:C{len(rows) + 1}")


def faithfulness_sheet(ws: Worksheet, run: dict) -> dict:
    """The judged cases with exactly what the judge saw, for calibration."""
    rows = []
    for i, row in enumerate(run["rows"], 2):
        score = row["scores"].get("faithfulness")
        if not score:
            continue
        data = judge_inputs(row["outputs"])
        r = len(rows) + 2
        rows.append([row["id"], "\n".join(row["messages"]), clip(data["answer"]), clip(data["source"]),
                     clip(data["tools"]), "pass" if score["score"] else "fail", clip(score.get("comment") or ""),
                     None, f'=IF(H{r}="","",IF(H{r}=F{r},"yes","no"))'])
    headers = [("Case ID", 26), ("User message(s)", 30), ("Answer judged", 70), ("Source text the judge saw", 70),
               ("Tool data the judge saw", 45), ("Judge verdict", 11), ("Judge reason", 60),
               ("Your rating", 11), ("Agrees with judge?", 12)]
    write_table(ws, headers, rows, input_cols=(8,))
    end = len(rows) + 1
    for i, values in enumerate(rows, 2):
        ws.row_dimensions[i].height = row_height(values[2], width=80)
        for col in (6, 8, 9):
            ws.cell(row=i, column=col).alignment = Alignment(horizontal="center", vertical="top")
    for text, fill in (("pass", PASS_FILL), ("fail", FAIL_FILL), ("yes", PASS_FILL), ("no", FAIL_FILL)):
        ws.conditional_formatting.add(f"F2:I{end}", CellIsRule(operator="equal", formula=[f'"{text}"'], fill=fill))
    add_dropdown(ws, f"H2:H{end}", "pass,fail")
    return {"end": end}


def summary_sheet(ws: Worksheet, run: dict, cols: dict, faith: dict) -> None:
    """Run details, metric scores as formulas over the Cases sheet, and how to use the review columns."""
    bold = Font(name=FONT, bold=True)
    ws["A1"] = "Evaluation results"
    ws["A1"].font = Font(name=FONT, bold=True, size=14)
    info = [("Experiment", run["experiment"]), ("Date", run["date"]), ("Note", run.get("note") or "")]
    info += [(f"Model ({k})", v) for k, v in run["models"].items()]
    for r, (label, value) in enumerate(info, 3):
        ws.cell(row=r, column=1, value=label).font = bold
        ws.cell(row=r, column=2, value=value).font = Font(name=FONT)

    top = len(info) + 4
    for col, name in enumerate(["Metric", "What it checks", "Passed", "Applicable", "Score"], 1):
        cell = ws.cell(row=top, column=col, value=name)
        cell.font = Font(name=FONT, bold=True, color="FFFFFF")
        cell.fill = HEADER_FILL
        cell.border = BORDER
    end = cols["end"]
    r = top
    for r, (metric, col) in enumerate(cols["metrics"].items(), top + 1):
        rng = f"Cases!{col}2:{col}{end}"
        values = [metric, METRIC_INFO.get(metric, ""), f'=COUNTIF({rng},"PASS")',
                  f'=COUNTIF({rng},"PASS")+COUNTIF({rng},"FAIL")', f'=IF(D{r}=0,"-",C{r}/D{r})']
        for c, value in enumerate(values, 1):
            cell = ws.cell(row=r, column=c, value=value)
            cell.font = Font(name=FONT)
            cell.border = BORDER
            cell.alignment = WRAP_TOP
        ws.cell(row=r, column=5).number_format = "0%"
    ws.conditional_formatting.add(f"E{top + 1}:E{r}", CellIsRule(operator="equal", formula=["1"], fill=PASS_FILL))
    ws.conditional_formatting.add(f"E{top + 1}:E{r}", CellIsRule(operator="lessThan", formula=["1"], fill=FAIL_FILL))

    extra = [("Average latency per case (s)", f"=AVERAGE(Cases!{cols['latency']}2:{cols['latency']}{end})", "0.0"),
             ("Cases you marked correct", f'=COUNTIF(Cases!{cols["verdict"]}2:{cols["verdict"]}{end},"correct")', "0"),
             ("Cases you marked wrong", f'=COUNTIF(Cases!{cols["verdict"]}2:{cols["verdict"]}{end},"wrong")', "0"),
             ("Judge agreement (your ratings)",
              f'=IF(COUNTA(Faithfulness!H2:H{faith["end"]})=0,"not rated yet",'
              f'COUNTIF(Faithfulness!I2:I{faith["end"]},"yes")/COUNTA(Faithfulness!H2:H{faith["end"]}))', "0%")]
    r += 2
    for label, formula, fmt in extra:
        ws.cell(row=r, column=1, value=label).font = bold
        cell = ws.cell(row=r, column=2, value=formula)
        cell.font = Font(name=FONT)
        cell.number_format = fmt
        cell.alignment = Alignment(horizontal="left")
        r += 1

    r += 1
    ws.cell(row=r, column=1, value="How to review").font = bold
    notes = ["Yellow columns are for you. Everything else comes from the run.",
             "Cases sheet: read each Agent reply, then pick 'correct' or 'wrong' in 'Your verdict' and add notes.",
             "Faithfulness sheet: read the answer against the source text and tool data, then pick 'pass' or "
             "'fail' in 'Your rating'. 'Agrees with judge?' and the judge agreement above fill in automatically.",
             "Score reasons sheet: why each evaluator gave PASS or FAIL. Use the filter on Result to see failures.",
             "Total cost is not in the run file; see the experiment in LangSmith."]
    for note in notes:
        r += 1
        ws.cell(row=r, column=1, value=note).font = Font(name=FONT)
    for col, width in zip("ABCDE", (32, 70, 10, 12, 10)):
        ws.column_dimensions[col].width = width


def main() -> None:
    """Build the workbook for the given (or latest) run."""
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_run_path()
    run = json.loads(path.read_text())
    categories = {c["id"]: c.get("category", "") for c in json.loads(DATASET.read_text())}
    metrics = list(run["summary"])

    wb = Workbook()
    summary = wb.active
    summary.title = "Summary"
    cols = cases_sheet(wb.create_sheet("Cases"), run, categories, metrics)
    reasons_sheet(wb.create_sheet("Score reasons"), run, metrics)
    faith = faithfulness_sheet(wb.create_sheet("Faithfulness"), run)
    summary_sheet(summary, run, cols, faith)

    out = path.with_suffix(".xlsx")
    wb.save(out)
    print(f"Wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
