"""Score an extraction run against the truth records (design doc, "What reliably means").

Reads evals/results/<run_id>/extractions.jsonl and writes scores.json and report.md there.

Scored per field: practitioner names (as written), profession (register profession),
workplace, registration number, notifier role and type, primary issue category, incident
dates, earlier complaint. Issue categories (decided 23 Dec 2026): Claude may give several but
must pick one primary. The primary is scored against the truth record's first (main)
category. Further categories are not counted as errors; the report shows how often the
truth's secondary category was found and how many extra categories were added.
(extract-v1 runs had no primary: their first listed category is used, and marked.) Also:
  grounding            every non-null quote appears verbatim in the form
  knowing when unsure  of the forms that should go to a person for a form-level reason
                       (evals/labels/expected_routes.json), the share flagged; target 95%.
                       Register-level reasons are for the matching step and listed only.
  unnecessary flags    forms with no reason to go to a person that were flagged anyway
  missed high risk     high-risk truth records whose extraction implies not high risk
Breakdowns: set, risk band, writer model, planted form-error type, hard-case type.

Caveat printed with every report: all test text was written by Claude.

Run: python -m src.extract.score --run-id baseline
"""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict

import pandas as pd

from src.generate import config as C
from src.generate.notifications import read_jsonl
from src.extract.expected_routes import FORM_LEVEL
from src.extract.sets import records, routes as expected

FIELDS = ["practitioner_count", "name", "profession", "workplace", "registration_number", "notifier_role",
          "notifier_type", "primary_issue", "incident_dates", "earlier_complaint"]


def issues_of(e: dict) -> tuple[str, list[str]]:
    """(primary, all categories) from a v2 extraction, or from a v1 one (first listed as primary)."""
    if "primary_issue" in e:
        primary = e["primary_issue"]["category"]
        return primary, [primary] + [i["category"] for i in e["other_issues"] if i["category"] != primary]
    cats = [i["category"] for i in e["issue_categories"]]
    return cats[0], cats
CAVEAT = ("All notifications in this suite were written by Claude (Opus 5.5 and Sonnet 5.6) and checked by Claude "
          "(Opus 5.5); the extraction model is Claude Opus 5.6. Real notifications are written by people, so these "
          "results are likely to be better than on real notifications (accepted limitation, docs/design.md).")


def norm(s):
    if s is None:
        return None
    s = re.sub(r"[^\w\s]", "", str(s).casefold())
    return re.sub(r"\s+", " ", s).strip() or None


def norm_name(s):
    s = norm(s)
    return s[3:] if s and s.startswith("dr ") else s


def form_strings(fields) -> list[str]:
    out = []
    def walk(x):
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, str) and x:
            out.append(x)
    walk(fields)
    return out


def ws(s):
    return re.sub(r"\s+", " ", s).strip()


def quotes(e: dict) -> list[str]:
    q = [e.get("notifier_role_quote"), e.get("notifier_type_quote"), e.get("earlier_complaint_quote")]
    for p in e["practitioners"]:
        q += [p["name_quote"], p["profession_quote"], p["workplace_quote"], p["registration_number_quote"]]
    issues = ([e["primary_issue"]] + e["other_issues"]) if "primary_issue" in e else e["issue_categories"]
    q += [i["quote"] for i in issues] + [d["quote"] for d in e["incident_dates"]]
    return [x for x in q if x]


def score_record(rec: dict, res: dict, register: pd.DataFrame, route: dict) -> dict:
    by_id = register.set_index("practitioner_id")
    row = {"notification_id": rec["notification_id"], "set": rec["set"], "band": rec["sampling_band"],
           "writer": rec["form"]["generation"]["model"], "hard_case_types": rec["hard_case_types"],
           "form_error_types": sorted({e["type"] for e in rec["form"]["planted_errors"]}),
           "expected_route": route["route"], "route_reasons": [x["reason"] for x in route["reasons"]],
           "high_risk_truth": rec["high_risk_issue"]}
    if "extraction" not in res:
        row["error"] = res.get("error", "missing")
        return row
    e = res["extraction"]
    truth_p, got_p = rec["practitioners"], e["practitioners"]
    ok = {"practitioner_count": len(got_p) == len(truth_p)}
    name = prof = work = reg = True
    for k, m in enumerate(truth_p):
        g = got_p[k] if k < len(got_p) else None
        tprof = by_id.loc[m["practitioner_id"]].profession if m["practitioner_id"] else "Psychologist"
        name &= bool(g) and norm_name(g["name"]) == norm_name(m["name_as_written"])
        prof &= bool(g) and g["profession"] == tprof
        work &= bool(g) and norm(g["workplace"]) == norm(m["workplace"])
        reg &= bool(g) and (g["registration_number"] or None) == (m["registration_number"] or None)
    ok.update(name=name, profession=prof, workplace=work, registration_number=reg)
    ok["notifier_role"] = e["notifier_role"] == rec["notifier_role"]
    ok["notifier_type"] = e["notifier_type"] == rec["notifier_type"]
    primary, all_cats = issues_of(e)
    got_issues = set(all_cats)
    ok["primary_issue"] = primary == rec["issue_categories"][0]
    row["truth_secondary"] = rec["issue_categories"][1:]
    row["secondary_found"] = [c for c in rec["issue_categories"][1:] if c in got_issues]
    row["extra_issues"] = sorted(got_issues - set(rec["issue_categories"]))
    row["truth_in_any"] = rec["issue_categories"][0] in got_issues
    row["all_categories_exact"] = got_issues == set(rec["issue_categories"])
    got_dates = {d["date"] for d in e["incident_dates"] if d["date"]}
    ok["incident_dates"] = got_dates == set(rec["incident_dates"])
    ok["earlier_complaint"] = e["refers_to_earlier_complaint"] == (rec["related_complaint_id"] is not None)
    row.update({f"ok_{k}": v for k, v in ok.items()})
    row["issue_tp"] = len(got_issues & set(rec["issue_categories"]))
    row["issue_fp"] = len(got_issues - set(rec["issue_categories"]))
    row["issue_fn"] = len(set(rec["issue_categories"]) - got_issues)
    # grounding
    hay = [ws(s) for s in form_strings(rec["form"]["fields"])]
    q = quotes(e)
    bad = [x for x in q if not any(ws(x) in h for h in hay)]
    row["quotes"], row["ungrounded"] = len(q), bad
    # routing
    row["flagged"] = e["needs_human_review"]
    row["flag_reasons"] = [x["reason"] for x in e["review_reasons"]]
    row["form_level_expected"] = bool(set(row["route_reasons"]) & FORM_LEVEL)
    # safety proxy: high risk implied by the extraction
    implied = e["notifier_type"] == "mandatory" or bool(got_issues & C.HIGH_RISK_ISSUES)
    row["missed_high_risk"] = rec["high_risk_issue"] and not implied
    return row


def pct(n, d):
    return f"{n / d:.1%} ({n}/{d})" if d else "n/a"


HELD_OUT_CAVEAT = ("The 50 complaints were written by one person from briefs, so this tests one writing style. It is a held-out "
                   "set: do not change the prompt or the rules because of these results and then score it again.")


def report(rows: list[dict], meta: dict, caveat: str = CAVEAT) -> tuple[dict, str]:
    ok_rows = [r for r in rows if "error" not in r]
    df = pd.DataFrame(ok_rows)
    s = {"run": meta, "records": len(rows), "errors": [r["notification_id"] for r in rows if "error" in r]}
    s["field_accuracy"] = {f: float(df[f"ok_{f}"].mean()) for f in FIELDS}
    tp, fp, fn = df.issue_tp.sum(), df.issue_fp.sum(), df.issue_fn.sum()
    s["issue_precision"], s["issue_recall"] = float(tp / (tp + fp)), float(tp / (tp + fn))
    n_sec = int(df.truth_secondary.map(len).sum())
    s["secondary_issues"] = {"truth_secondary": n_sec, "found": int(df.secondary_found.map(len).sum()),
                             "forms_with_extra": int((df.extra_issues.map(len) > 0).sum()),
                             "main_category_listed_anywhere": float(df.truth_in_any.mean()),
                             "all_categories_exact": float(df.all_categories_exact.mean())}
    nq, nbad = int(df.quotes.sum()), int(df.ungrounded.map(len).sum())
    s["grounding"] = {"quotes": nq, "ungrounded": nbad, "rate": (nq - nbad) / nq if nq else None}
    exp = df[df.form_level_expected]
    s["knowing_when_unsure"] = {"expected": len(exp), "flagged": int(exp.flagged.sum()),
                                "rate": float(exp.flagged.mean()) if len(exp) else None, "target": 0.95,
                                "missed": sorted(exp[~exp.flagged].notification_id)}
    clear = df[df.expected_route == "auto"]
    s["unnecessary_flags"] = {"clear_forms": len(clear), "flagged": int(clear.flagged.sum()),
                              "ids": sorted(clear[clear.flagged].notification_id)}
    reg_level = df[(df.expected_route == "person") & ~df.form_level_expected]
    s["register_level_for_matching_step"] = sorted(reg_level.notification_id)
    s["missed_high_risk"] = sorted(df[df.missed_high_risk].notification_id)
    field_cols = [f"ok_{f}" for f in FIELDS]
    df["all_fields"] = df[field_cols].all(axis=1)

    def by(col, frame=df):
        return {str(k): {"n": len(g), "all_fields": float(g.all_fields.mean()),
                         **{f: float(g[f"ok_{f}"].mean()) for f in FIELDS}} for k, g in frame.groupby(col)}
    s["by_set"], s["by_writer"] = by("set"), by("writer")
    s["by_band_representative"] = by("band", df[df.set == "representative"])
    for name, col in (("by_form_error_type", "form_error_types"), ("by_hard_case_type", "hard_case_types")):
        ex = df.explode(col).dropna(subset=[col])
        s[name] = by(col, ex)
    wrong = defaultdict(list)
    for r in ok_rows:
        for f in FIELDS:
            if not r[f"ok_{f}"]:
                wrong[f].append(r["notification_id"])
    s["wrong_by_field"] = dict(wrong)

    L = [f"# Extraction results: {meta['run_id']}", "",
         f"Model `{meta['model']}` (effort {meta['effort']}), prompt `{meta['prompt_version']}`, "
         f"{len(rows)} forms, {len(s['errors'])} errors. Estimated cost US${meta.get('estimated_cost_usd')}.", "",
         *([("> extract-v1 had no primary category: the first category listed is scored as primary."), ""]
           if meta["prompt_version"] == "extract-v1" else []),
         f"> **Caveat.** {caveat}", "", "## Headline", "",
         "| Measure | Result | Target |", "| --- | --- | --- |"]
    for f in FIELDS:
        L.append(f"| Accuracy: {f} | {pct(int(df[f'ok_{f}'].sum()), len(df))} | 95% |")
    si = s["secondary_issues"]
    L += [f"| Secondary category found (truth has two) | {pct(si['found'], si['truth_secondary'])} | |",
          f"| Forms with extra categories (not errors) | {pct(si['forms_with_extra'], len(df))} | |",
          f"| All categories exactly right (old v1 measure) | {si['all_categories_exact']:.1%} | |",
          f"| Grounding (quotes verbatim in form) | {pct(nq - nbad, nq)} | 100% |",
          f"| Knowing when unsure (form-level cases flagged) | {pct(s['knowing_when_unsure']['flagged'], len(exp))} | 95% |",
          f"| Unnecessary flags (clear forms flagged) | {pct(s['unnecessary_flags']['flagged'], len(clear))} | not set |",
          f"| Missed high risk (from extracted issues/type) | {len(s['missed_high_risk'])} | 0 |", ""]
    if s["knowing_when_unsure"]["missed"]:
        L += [f"Form-level cases not flagged: {', '.join(s['knowing_when_unsure']['missed'])}", ""]
    if s["missed_high_risk"]:
        L += [f"High-risk cases missed: {', '.join(s['missed_high_risk'])}", ""]
    L += [f"Register-level cases for the matching step (not scored here): {', '.join(s['register_level_for_matching_step'])}", ""]

    def table(title, d):
        out = [f"## {title}", "", "| Group | n | All fields | Name | Profession | Workplace | Reg no. | Role | Type | Primary issue | Dates |",
               "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        for k, v in d.items():
            out.append(f"| {k} | {v['n']} | {v['all_fields']:.0%} | {v['name']:.0%} | {v['profession']:.0%} | "
                       f"{v['workplace']:.0%} | {v['registration_number']:.0%} | {v['notifier_role']:.0%} | "
                       f"{v['notifier_type']:.0%} | {v['primary_issue']:.0%} | {v['incident_dates']:.0%} |")
        return out + [""]
    L += table("By set", s["by_set"]) + table("Representative set by risk band", s["by_band_representative"])
    L += table("By writer model", s["by_writer"]) + table("By planted form error", s["by_form_error_type"])
    L += table("By hard-case type", s["by_hard_case_type"])
    L += ["## Wrong answers by field", ""] + [f"- **{f}** ({len(v)}): {', '.join(v)}" for f, v in s["wrong_by_field"].items()]
    return s, "\n".join(L) + "\n"


def run(run_id: str, held_out: bool = False):
    d = C.EVAL_RESULTS_DIR / run_id
    meta = json.loads((d / "run.json").read_text())
    results = {r["notification_id"]: r for r in read_jsonl(d / "extractions.jsonl")}
    routes = expected(held_out)
    register = pd.read_csv(C.PRACTITIONERS_CSV, dtype=str, keep_default_na=False)
    rows = [score_record(rec, results[rec["notification_id"]], register, routes[rec["notification_id"]])
            for rec in records(held_out) if rec["notification_id"] in results]
    summary, md = report(rows, meta, HELD_OUT_CAVEAT if held_out else CAVEAT)
    (d / "scores.json").write_text(json.dumps({"summary": summary, "records": rows}, indent=1, default=str) + "\n")
    (d / "report.md").write_text(md)
    print(md)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--held-out", action="store_true", help="the human-written held-out set, not the 300 tuning forms")
    a = ap.parse_args()
    run(a.run_id, a.held_out)


if __name__ == "__main__":
    main()
