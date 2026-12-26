"""Audit list: what was fast-tracked, why it was allowed, and what Claude flagged. No API calls.

Uses only what the pipeline knew at the time, never the truth records, so it works the same way on
real use. Writes to evals/results/<run_id>/:
  audit.xlsx   Summary; Fast-tracked (one row each, flagged first, with boxes for the reviewer); All forms
  audit.jsonl  the same decisions for a program to read

Run: python -m src.score.audit --run-id <id> --extraction-run <id> [--held-out]
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import date, datetime, timezone

from src.extract.score import issues_of
from src.extract.sets import records
from src.generate import config as C
from src.generate.notifications import read_jsonl
from src.generate.xlsx import write_xlsx
from src.match.match import MATCH_VERSION, load_register
from src.score.evaluate import load_histories
from src.score.fast_track import MAX_SCORE, RULE_VERSION, triage

REASONS = {"high_risk_issue": "High-risk issue", "mandatory": "Mandatory notification",
           "score_over_threshold": f"Risk score over {MAX_SCORE}", "match_not_clean": "Practitioner not clearly matched to the register",
           "practitioner_in_doubt": "Claude was unsure who the practitioner is",
           "quote_not_found": "A supporting quote is not in the form", "nsw_or_qld": "NSW or Queensland practitioner",
           "no_extraction": "Claude could not read the form"}
FLAGS = {"field_narrative_conflict": "Form and story disagree", "practitioner_unclear": "Unclear which practitioner",
         "date_unclear": "Date unclear", "issue_unclear": "Issue unclear", "other": "Other"}
FLAGGED, CLEAR = "1. Flagged", "2. No flags"


def decisions(recs, results: dict, register: list[dict], held: dict) -> list[dict]:
    by_id = {r["practitioner_id"]: r for r in register}
    out = []
    for rec in recs:
        x, fields = results.get(rec["notification_id"], {}), rec["form"]["fields"]
        e = x.get("extraction")
        res = triage(fields, e, date.fromisoformat(rec["date_received"]), register, held)
        out.append({
            "notification_id": rec["notification_id"], "date_received": rec["date_received"], "route": res["route"],
            "blocked_by": res["reasons"], "flags": res["flags"], "priority": FLAGGED if res["flags"] else CLEAR,
            "practitioners": [{"practitioner_id": i, "register_name": f"{by_id[i]['first_name']} {by_id[i]['last_name']}",
                               "profession": by_id[i]["profession"], "workplace": by_id[i]["practice_name"],
                               "state": by_id[i]["state"], "score": s["score"]} for i, s in res["scores"].items()],
            "issues": issues_of(e)[1] if e else [], "issue_quote": e["primary_issue"]["quote"] if e else "",
            "what_happened": fields["incident"]["what_happened"],
            "versions": {"rule": RULE_VERSION, "max_score": MAX_SCORE, "match": MATCH_VERSION, "prompt": x.get("prompt_version"),
                         "model": x.get("model"), "request_id": x.get("request_id")}})
    return out


def flag_text(flags: list[dict]) -> str:
    return "\n".join(f"{FLAGS.get(f['reason'], f['reason'])}: {f['detail']}" for f in flags) or "None"


def sheets(rows: list[dict], extraction_run: str) -> list[dict]:
    fast = sorted((r for r in rows if r["route"] == "fast_track"), key=lambda r: (r["priority"], r["notification_id"]))
    count, why = Counter(r["priority"] for r in fast), Counter(b for r in rows for b in r["blocked_by"])
    summary = [["Forms", len(rows)], ["Fast-tracked", len(fast)], *[[f"   {p[3:]}", count[p]] for p in (FLAGGED, CLEAR)],
               ["Sent to a person", len(rows) - len(fast)], *[[f"   {REASONS[k]}", n] for k, n in why.most_common()],
               ["", ""], ["A form can be sent to a person for several reasons.", ""],
               ["Rule", RULE_VERSION], ["Matcher", MATCH_VERSION], ["Extraction run", extraction_run],
               ["List made (UTC)", f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M}"]]

    def people(r, f):
        return "\n".join(str(f(p)) for p in r["practitioners"])
    head = ["Order to check", "Form", "Received", "Practitioner on the register", "Issue Claude chose", "Quote for the issue",
            f"Risk score (limit {MAX_SCORE})", "What Claude flagged", "What the person wrote", "Versions"]
    boxes = ["Reviewer", "Right to fast-track? (yes / no)", "Notes"]
    fast_rows = [[(h, "brief_head") for h in head] + [(b, "box_head") for b in boxes]] + [
        [(str(v), "brief") for v in (
            r["priority"], r["notification_id"], r["date_received"],
            people(r, lambda p: f"{p['register_name']} ({p['practitioner_id']}), {p['profession']}, {p['workplace']}, {p['state']}"),
            "\n".join(r["issues"]), r["issue_quote"], people(r, lambda p: p["score"]), flag_text(r["flags"]), r["what_happened"],
            f"{r['versions']['rule']}, {r['versions']['match']}, {r['versions']['prompt']}, {r['versions']['model']}, {r['versions']['request_id']}")]
        + [("", "box")] * len(boxes) for r in fast]
    all_rows = [[(h, "brief_head") for h in ("Form", "Received", "Outcome", "Why it went to a person", "Issues", "What Claude flagged")]] + [
        [(v, "brief") for v in (r["notification_id"], r["date_received"], "Fast-tracked" if r["route"] == "fast_track" else "Person",
                                "\n".join(REASONS[b] for b in r["blocked_by"]), "\n".join(r["issues"]), flag_text(r["flags"]))] for r in rows]
    return [{"name": "Summary", "widths": [58, 30], "rows": [[(str(a), "text"), (str(b), "text")] for a, b in summary]},
            {"name": "Fast-tracked", "widths": [22, 10, 12, 38, 26, 36, 12, 60, 70, 30, 14, 18, 36], "rows": fast_rows, "freeze": (1, 2)},
            {"name": "All forms", "widths": [10, 12, 14, 36, 34, 80], "rows": all_rows, "freeze": (1, 1)}]


def run(run_id: str, extraction_run: str, held_out: bool = False) -> list[dict]:
    d = C.EVAL_RESULTS_DIR / run_id
    if (d / "audit.xlsx").exists():
        raise SystemExit(f"{d / 'audit.xlsx'} exists and may hold a reviewer's notes; use a new --run-id")
    results = {r["notification_id"]: r for r in read_jsonl(C.EVAL_RESULTS_DIR / extraction_run / "extractions.jsonl")}
    rows = decisions(records(held_out), results, load_register(), load_histories()[0])
    d.mkdir(parents=True, exist_ok=True)
    write_xlsx(d / "audit.xlsx", sheets(rows, extraction_run))
    (d / "audit.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    fast = [r for r in rows if r["route"] == "fast_track"]
    print(f"{len(rows)} forms, {len(fast)} fast-tracked:", dict(Counter(r["priority"] for r in fast)), "->", (d / "audit.xlsx").relative_to(C.ROOT))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--extraction-run", required=True)
    ap.add_argument("--held-out", action="store_true", help="the human-written held-out set, not the 300 tuning forms")
    a = ap.parse_args()
    run(a.run_id, a.extraction_run, a.held_out)


if __name__ == "__main__":
    main()
