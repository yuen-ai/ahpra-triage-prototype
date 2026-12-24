"""Score the 300 forms with PRONE-HP and show what each fast-track threshold would do.
No API calls. The fast-track rule itself is not built here: its threshold is not chosen yet.

Two versions of every score:
  with_current      the new complaint counts as a complaint, and its issue as a recent one
  history_only      only complaints received before it count
Three sources:
  truth             the true practitioner and issue, with the history Ahpra holds
  pipeline          the practitioner the matcher chose and the issue Claude extracted
  full_history      truth, with the NSW/QLD complaints Ahpra does not hold put back. Only
                    possible because the data is synthetic; shows how much is hidden

"Otherwise eligible" means every other fast-track check that exists so far passes: matched
automatically, not flagged by Claude, voluntary, and no high-risk issue extracted.
(Consistency across repeated runs is also a check, and has not been tested yet.)

Run: python -m src.score.evaluate --run-id 2026-12-24-score-v1 \
         --match-run 2026-12-24-match-v2 --extraction-run 2026-12-23-v3
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import date

import pandas as pd

from src.extract.score import issues_of
from src.generate import config as C
from src.generate.history import build_history
from src.generate.notifications import read_jsonl
from src.score.prone_hp import SCORE_VERSION, score

SETS = ["representative", "hard_cases", "stress_test"]
VERSIONS = ["with_current", "history_only"]
THRESHOLDS = [4, 9, 14, 19, 24, 29]
BANDS = [("0-4", 0, 4), ("5-9", 5, 9), ("10-14", 10, 14), ("15-19", 15, 19), ("20-24", 20, 24),
         ("25-29", 25, 29), ("30-34", 30, 34), ("35+", 35, 999)]


def by_practitioner(rows) -> dict[str, list]:
    out = defaultdict(list)
    for r in rows:
        out[r["practitioner_id"]].append((date.fromisoformat(r["date_received"]), r["issue_category"]))
    return out


def load_histories() -> tuple[dict, dict]:
    """(held by Ahpra, full). The full history is rebuilt from the seed and must reproduce the held file."""
    with open(C.HISTORY_CSV, encoding="utf-8", newline="") as f:
        held = list(csv.DictReader(f))
    full, rebuilt, _ = build_history(pd.read_csv(C.PRACTITIONERS_CSV, dtype=str, keep_default_na=False))
    if rebuilt.to_dict("records") != held:
        raise SystemExit("complaint_history.csv does not match the generator; the full history cannot be trusted")
    return by_practitioner(held), by_practitioner(full.to_dict("records"))


def run(run_id: str, match_run: str, extraction_run: str) -> dict:
    with open(C.PRACTITIONERS_CSV, encoding="utf-8", newline="") as f:
        register = {r["practitioner_id"]: r for r in csv.DictReader(f)}
    held, full = load_histories()
    recs = [r for s in SETS for r in read_jsonl(C.NOTIFICATIONS_DIR / f"{s}.jsonl")]
    matches = {r["notification_id"]: r for r in read_jsonl(C.EVAL_RESULTS_DIR / match_run / "matches.jsonl")
               if r["source"] == "extracted"}
    got = {r["notification_id"]: r["extraction"] for r in read_jsonl(C.EVAL_RESULTS_DIR / extraction_run / "extractions.jsonl")}

    def both(pid, history, on, issue):
        return {v: score(register[pid], history[pid] if pid in history else [], on, issue if v == "with_current" else None)
                for v in VERSIONS}

    rows = []
    for r in recs:
        nid, on = r["notification_id"], date.fromisoformat(r["date_received"])
        e, m = got[nid], matches[nid]
        issue, cats = issues_of(e)
        true_ids = [p["practitioner_id"] for p in r["practitioners"] if p["practitioner_id"]]
        found = [p["practitioner_id"] for p in m["practitioners"] if p["route"] == "auto"]
        rows.append({
            "notification_id": nid, "set": r["set"], "high_risk_truth": r["high_risk_issue"],
            "truth": {p: both(p, held, on, r["issue_categories"][0]) for p in true_ids},
            "full_history": {p: both(p, full, on, r["issue_categories"][0]) for p in true_ids},
            "pipeline": {p: both(p, held, on, issue) for p in found},
            "otherwise_eligible": (m["route"] == "auto" and not e["needs_human_review"]
                                   and e["notifier_type"] == "voluntary" and not set(cats) & C.HIGH_RISK_ISSUES)})

    def top(row, source, v):  # a form with several practitioners takes the highest score
        return max((x[v]["score"] for x in row[source].values()), default=None)

    s = {"run_id": run_id, "score_version": SCORE_VERSION, "match_run": match_run, "extraction_run": extraction_run,
         "forms": len(rows), "forms_with_a_score": sum(bool(r["pipeline"]) for r in rows),
         "otherwise_eligible": sum(r["otherwise_eligible"] for r in rows)}
    for v in VERSIONS:
        pairs = [(r["notification_id"], x[v]["score"], r["truth"][p][v]["score"])
                 for r in rows for p, x in r["pipeline"].items() if p in r["truth"]]
        el = [r for r in rows if r["otherwise_eligible"]]
        low = [(r["truth"][p][v]["score"], r["full_history"][p][v]["score"]) for r in rows for p in r["truth"]
               if register[p]["complaint_history_coverage"] == "partial"]
        s[v] = {
            "pipeline_equals_truth": [sum(a == b for _, a, b in pairs), len(pairs)],
            "different": [f"{n}: {a} (truth {b})" for n, a, b in pairs if a != b],
            "bands": {src: {k: sum(1 for r in rows if (src != "representative" or r["set"] == src)
                                   and top(r, "truth", v) is not None and lo <= top(r, "truth", v) <= hi)
                            for k, lo, hi in BANDS} for src in ("all", "representative")},
            "nsw_qld_underscored": [sum(b > a for a, b in low), len(low)],
            "thresholds": {t: (lambda ok: {
                "fast_tracked": len(ok), "representative": sum(r["set"] == "representative" for r in ok),
                "high_risk_truth": sum(r["high_risk_truth"] for r in ok),
                "nsw_qld": sum(any(register[p]["complaint_history_coverage"] == "partial" for p in r["pipeline"]) for r in ok),
                "over_threshold_with_full_history": sum(top(r, "full_history", v) > t for r in ok),
                "scores_30_or_more_with_full_history": sum(top(r, "full_history", v) >= 30 for r in ok),
            })([r for r in el if top(r, "pipeline", v) <= t]) for t in THRESHOLDS}}
    d = C.EVAL_RESULTS_DIR / run_id
    d.mkdir(parents=True, exist_ok=True)
    (d / "scores.json").write_text(json.dumps(s, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (d / "report.md").write_text(report(s), encoding="utf-8")
    with open(d / "risk_scores.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return s


def report(s: dict) -> str:
    names = {"with_current": "New complaint counted", "history_only": "Earlier complaints only"}
    L = [f"# PRONE-HP scoring results: {s['run_id']}", "",
         f"Scorer `{s['score_version']}` (plain code). Matching `{s['match_run']}`, extraction `{s['extraction_run']}`.", "",
         "> **Caveat.** Synthetic data. The representative set is deliberately balanced across risk bands, and complaint "
         "history is far more common than in reality, so these counts do not predict real workloads. The score is the "
         "risk of another complaint, not of harm.", "",
         f"{s['forms_with_a_score']} of {s['forms']} forms have at least one automatically matched practitioner to score. "
         f"{s['otherwise_eligible']} pass every other fast-track check built so far.", "",
         "## Checks", "", "| Measure | " + " | ".join(names[v] for v in VERSIONS) + " |", "| --- | --- | --- |",
         "| Pipeline score equals true score | " + " | ".join("{}/{}".format(*s[v]["pipeline_equals_truth"]) for v in VERSIONS) + " |",
         "| NSW/QLD practitioners scored too low (missing history) | "
         + " | ".join("{}/{}".format(*s[v]["nsw_qld_underscored"]) for v in VERSIONS) + " |", ""]
    for v in VERSIONS:
        if s[v]["different"]:
            L += [f"Different ({names[v].lower()}): " + "; ".join(s[v]["different"]), ""]
    L += ["## True scores by band", "", "| Band | " + " | ".join(f"{names[v]}: all / representative" for v in VERSIONS) + " |",
          "| --- | --- | --- |"]
    L += [f"| {b} | " + " | ".join(f"{s[v]['bands']['all'][b]} / {s[v]['bands']['representative'][b]}" for v in VERSIONS) + " |"
          for b, _, _ in BANDS]
    for v in VERSIONS:
        L += ["", f"## If the threshold were... ({names[v].lower()})", "",
              "| Fast-track at or below | Forms | Of them, representative | High-risk issue or mandatory (truth) | NSW/QLD | "
              "Over the threshold if the missing history were known | 30+ if it were known |",
              "| --- | --- | --- | --- | --- | --- | --- |"]
        L += [f"| {t} | " + " | ".join(str(x) for x in d.values()) + " |" for t, d in s[v]["thresholds"].items()]
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    for a in ("--run-id", "--match-run", "--extraction-run"):
        ap.add_argument(a, required=True)
    a = ap.parse_args()
    print(report(run(a.run_id, a.match_run, a.extraction_run)))


if __name__ == "__main__":
    main()
