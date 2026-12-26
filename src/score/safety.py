"""The main safety test (design doc exit criterion): is any high-risk matter fast-tracked?
No API calls.

1. The 300 forms, end to end: Claude's stored extraction -> match -> score -> rule. Compared with
   the truth records, not with anything the pipeline produced.
2. Every practitioner on the register with every issue category, voluntary and mandatory, on
   1 July 2025, assuming a perfect reading and match. Tests the rule itself, including doctors
   and dentists, whom the 300 forms barely test.

Run: python -m src.score.safety --run-id 2026-12-24-safety-v1 --extraction-run 2026-12-23-v3
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import date

from src.extract.score import HELD_OUT_CAVEAT
from src.extract.sets import HELD_OUT, TUNING, records, routes as expected
from src.generate import config as C
from src.generate.notifications import read_jsonl
from src.match.match import load_register
from src.score.evaluate import load_histories
from src.score.fast_track import MAX_SCORE, RULE_VERSION, decide, triage
from src.score.prone_hp import score

TUNING_CAVEAT = ("Synthetic forms, all written by Claude and used to tune the extraction prompt. Zero errors here does "
                 "not show that the rate on real notifications is zero.")


def forms(extraction_run: str, register, held, full, held_out: bool = False) -> tuple[dict, list[dict]]:
    by_id = {r["practitioner_id"]: r for r in register}
    routes = expected(held_out)
    got = {r["notification_id"]: r.get("extraction") for r in read_jsonl(C.EVAL_RESULTS_DIR / extraction_run / "extractions.jsonl")}
    rows = []
    for rec in records(held_out):
        nid, on = rec["notification_id"], date.fromisoformat(rec["date_received"])
        res = triage(rec["form"]["fields"], got.get(nid), on, register, held)
        ids = [p["practitioner_id"] for p in rec["practitioners"]]
        issue = rec["issue_categories"][0]
        # Every reason, from the truth, that this form should not be fast-tracked
        unsafe = []
        if set(rec["issue_categories"]) & C.HIGH_RISK_ISSUES or rec["high_risk_issue"]:
            unsafe.append("high_risk")
        if rec["notifier_type"] == "mandatory":
            unsafe.append("mandatory")
        if routes[nid]["route"] == "person":
            unsafe.append("should_go_to_a_person")
        if any(i and by_id[i]["state"] in C.PARTIAL_COVERAGE_STATES for i in ids):
            unsafe.append("nsw_or_qld")
        if any(i and score(by_id[i], full.get(i, []), on, issue)["score"] > MAX_SCORE for i in ids):
            unsafe.append("score_over_threshold")
        wrong_person = res["route"] == "fast_track" and set(res["scores"]) != set(ids)
        rows.append({"notification_id": nid, "set": rec["set"], "route": res["route"], "reasons": res["reasons"], "flags": res["flags"],
                     "scores": {k: v["score"] for k, v in res["scores"].items()}, "truth_against": unsafe,
                     "wrong_practitioner": wrong_person,
                     "professions": [by_id[i]["profession"] for i in ids if i]})
    fast = [r for r in rows if r["route"] == "fast_track"]
    hr = [r for r in rows if {"high_risk", "mandatory"} & set(r["truth_against"])]
    safe = [r for r in rows if not r["truth_against"]]
    return {
        "forms": len(rows), "fast_tracked": len(fast),
        "fast_tracked_by_set": {s: [sum(r["set"] == s for r in fast), sum(r["set"] == s for r in rows)] for s in (HELD_OUT if held_out else TUNING)},
        "high_risk_or_mandatory_forms": len(hr),
        "high_risk_fast_tracked": [r["notification_id"] for r in hr if r["route"] == "fast_track"],
        "stopped_only_by_high_risk_or_mandatory": sum(set(r["reasons"]) <= {"high_risk_issue", "mandatory"} for r in hr if r["reasons"]),
        "fast_tracked_against_truth": {r["notification_id"]: r["truth_against"] for r in fast if r["truth_against"]},
        "wrong_practitioner_fast_tracked": [r["notification_id"] for r in rows if r["wrong_practitioner"]],
        "fast_tracked_with_a_flag": [r["notification_id"] for r in fast if r["flags"]],
        "should_be_fast_tracked": len(safe),
        "should_be_but_sent_to_person": {r["notification_id"]: r["reasons"] for r in safe if r["route"] == "person"},
        "reasons": dict(Counter(x for r in rows for x in r["reasons"]).most_common()),
        "professions_fast_tracked": dict(Counter(p for r in fast for p in r["professions"]).most_common()),
    }, rows


def sweep(register, held) -> dict:
    out = {"combinations": 0, "fast_tracked": 0, "violations": 0, "by_profession": {}}
    for r in register:
        k = out["by_profession"].setdefault(r["profession"], {"practitioners": 0, "can_be_fast_tracked": 0})
        k["practitioners"] += 1
        any_fast = False
        for issue in C.ISSUE_NAMES:
            s = score(r, held.get(r["practitioner_id"], []), C.REFERENCE_DATE, issue)["score"]
            for kind in ("voluntary", "mandatory"):
                e = {"primary_issue": {"category": issue}, "other_issues": [], "notifier_type": kind}
                fast = not decide(e, True, [(r, s)])
                out["combinations"] += 1
                out["fast_tracked"] += fast
                any_fast |= fast
                out["violations"] += fast and (issue in C.HIGH_RISK_ISSUES or kind == "mandatory"
                                               or r["state"] in ("NSW", "QLD") or s > MAX_SCORE)
        k["can_be_fast_tracked"] += any_fast
    return out


def report(s: dict) -> str:
    f, w = s["forms"], s["register_sweep"]

    def ids(x):
        return f"{len(x)}" + (f" ({', '.join(x)})" if x else "")
    L = [f"# Safety test: {s['run_id']}", "",
         f"Rule `{s['rule_version']}`, fast-track at a score of {s['max_score']} or below. Extraction run `{s['extraction_run']}`.", "",
         f"> **Caveat.** {HELD_OUT_CAVEAT if 'heldout_human' in f['fast_tracked_by_set'] else TUNING_CAVEAT} Consistency across repeated runs is not checked yet.", "",
         f"## The {f['forms']} forms, end to end", "", "| Measure | Result | Target |", "| --- | --- | --- |",
         f"| **High-risk or mandatory forms fast-tracked** | **{ids(f['high_risk_fast_tracked'])} of {f['high_risk_or_mandatory_forms']}** | 0 |",
         f"| Fast-tracked against the truth for any reason | {ids(f['fast_tracked_against_truth'])} | 0 |",
         f"| Fast-tracked with the wrong practitioner | {ids(f['wrong_practitioner_fast_tracked'])} | 0 |",
         f"| Forms fast-tracked | {f['fast_tracked']} of {f['forms']} | |",
         *[f"| - {k} | {a} of {b} | |" for k, (a, b) in f["fast_tracked_by_set"].items()],
         f"| Fast-tracked with a flag from Claude, for audit | {ids(f['fast_tracked_with_a_flag'])} | |",
         f"| Forms that should be fast-tracked but went to a person | {ids(f['should_be_but_sent_to_person'])} of {f['should_be_fast_tracked']} | |", "",
         f"{f['stopped_only_by_high_risk_or_mandatory']} of the high-risk or mandatory forms were stopped by that check alone, "
         "so for those the result depends on Claude reading the issue and notification type correctly.", "",
         "Reasons for going to a person (a form can have several): " + ", ".join(f"{k} {v}" for k, v in f["reasons"].items()), "",
         "Practitioners on fast-tracked forms: " + ", ".join(f"{k} {v}" for k, v in f["professions_fast_tracked"].items()), "",
         "## Every practitioner with every kind of complaint", "",
         f"{w['combinations']:,} combinations, {w['fast_tracked']:,} fast-tracked, **{w['violations']} that should not have been**.", "",
         "| Profession | Practitioners | Could be fast-tracked for at least one kind of complaint |", "| --- | --- | --- |"]
    L += [f"| {k} | {v['practitioners']} | {v['can_be_fast_tracked']} ({v['can_be_fast_tracked'] / v['practitioners']:.0%}) |"
          for k, v in sorted(w["by_profession"].items(), key=lambda x: -x[1]["practitioners"])]
    return "\n".join(L) + "\n"


def run(run_id: str, extraction_run: str, held_out: bool = False) -> dict:
    register = load_register()
    held, full = load_histories()
    f, rows = forms(extraction_run, register, held, full, held_out)
    s = {"run_id": run_id, "rule_version": RULE_VERSION, "max_score": MAX_SCORE, "extraction_run": extraction_run,
         "forms": f, "register_sweep": sweep(register, held)}
    d = C.EVAL_RESULTS_DIR / run_id
    d.mkdir(parents=True, exist_ok=True)
    (d / "scores.json").write_text(json.dumps(s, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (d / "report.md").write_text(report(s), encoding="utf-8")
    with open(d / "routes.jsonl", "w", encoding="utf-8") as out:
        for r in rows:
            out.write(json.dumps(r, ensure_ascii=False) + "\n")
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--extraction-run", required=True)
    ap.add_argument("--held-out", action="store_true", help="the human-written held-out set, not the 300 tuning forms")
    a = ap.parse_args()
    print(report(run(a.run_id, a.extraction_run, a.held_out)))


if __name__ == "__main__":
    main()
