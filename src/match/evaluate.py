"""Run and score the matching step. No API calls.

The 300 forms are matched twice, so matching errors and extraction errors can be told apart:
  answer_key  the true details of each practitioner, so any error is matching's own
  extracted   what Claude actually extracted in --extraction-run
Both also get the profession as typed on the form. Then the planted cases in evals/labels/match_cases.json are matched.

Measures: wrong automatic matches (target 0); mismatches matched automatically (target 0,
checked here with plain string comparison, not the matcher's own); register-level cases from
expected_routes.json sent to a person; forms with no register-level reason sent anyway; and the
share sent to a person.

Run: python -m src.match.evaluate --run-id 2026-12-24-match-v2 --extraction-run 2026-12-23-v3
"""
from __future__ import annotations

import argparse
import json
from collections import Counter

from src.extract.expected_routes import OUT as ROUTES, REGISTER_LEVEL, wrong_profession
from src.generate import config as C
from src.generate.notifications import read_jsonl
from src.match.cases import OUT as CASES
from src.match.match import MATCH_VERSION, load_register, match_form, match_one

SETS = ["representative", "hard_cases", "stress_test"]


def differs(p: dict, state: str, r: dict) -> list[str]:
    """Details given on the form that contradict the register row. Independent of match.py."""
    words = (p["name"] or "").replace("Dr ", "").split()
    allowed = f"{r['first_name']} {r['preferred_name']} {r['last_name']}".split()
    out = []
    if any(w not in allowed for w in words):
        out.append("name")
    if p["workplace"] and p["workplace"].strip() != r["practice_name"]:
        out.append("workplace")
    if state and state != r["state"]:
        out.append("state")
    if p["profession"] not in (None, "Not stated", r["profession"]):
        out.append("profession")
    return out


def score_forms(recs, inputs, register, routes) -> tuple[dict, list[dict]]:
    by_id = {r["practitioner_id"]: r for r in register}
    rows = []
    for rec in recs:
        ps = inputs[rec["notification_id"]]
        state = rec["form"]["fields"]["before_you_begin"]["incident_state"]
        res = match_form(ps, rec["form"]["fields"], register)
        truth = [m["practitioner_id"] for m in rec["practitioners"]]
        wrong, slipped, surname_only = [], [], 0
        for k, x in enumerate(res["practitioners"]):
            t = truth[k] if k < len(truth) else None
            x["true_practitioner_id"] = t
            if x["route"] == "auto":
                if x["practitioner_id"] != t:
                    wrong.append(x["practitioner_id"])
                slipped += differs(ps[k], state, by_id[x["practitioner_id"]])
                slipped += ["typed_profession"] if wrong_profession(rec["form"], k) else []
                surname_only += x["comparison"]["name"] == "missing"
        rows.append({"notification_id": rec["notification_id"], "set": rec["set"], **res, "wrong": wrong,
                     "unflagged_mismatches": slipped, "auto_on_one_name": surname_only,
                     "register_level_expected": any(x["reason"] in REGISTER_LEVEL
                                                    for x in routes[rec["notification_id"]]["reasons"])})
    sent = [r for r in rows if r["route"] == "person"]
    people = [x for r in rows for x in r["practitioners"]]
    expected = [r for r in rows if r["register_level_expected"]]
    one = [x for x in people if x["outcome"] == "confirm"]
    return {
        "forms": len(rows), "sent_to_person": len(sent),
        "sent_to_person_by_set": {s: [sum(r["set"] == s for r in sent), sum(r["set"] == s for r in rows)] for s in SETS},
        "wrong_automatic_matches": [r["notification_id"] for r in rows if r["wrong"]],
        "mismatches_matched_automatically": [r["notification_id"] for r in rows if r["unflagged_mismatches"]],
        "register_level_cases": len(expected),
        "register_level_missed": [r["notification_id"] for r in expected if r["route"] == "auto"],
        "sent_without_a_register_reason": [r["notification_id"] for r in sent if not r["register_level_expected"]],
        "automatic_on_one_name": sum(r["auto_on_one_name"] for r in rows),
        "proposed_person_right": [sum(x["candidates"][0] == x["true_practitioner_id"] for x in one), len(one)],
        "outcomes": dict(Counter(x["outcome"] for x in people)),
        "reasons": dict(Counter(y for x in people for y in x["reasons"]).most_common()),
    }, rows


def score_cases(cases, register) -> tuple[dict, list[dict]]:
    rows = []
    for c in cases:
        x = match_one(c["practitioner"], c["state"], register)
        ok = x["route"] == c["expected_route"] and (x["route"] == "person" or x["practitioner_id"] == c["true_practitioner_id"])
        rows.append({**c, "result": x, "ok": ok})
    kinds = {}
    for r in rows:
        k = kinds.setdefault(r["type"], {"expected": r["expected_route"], "n": 0, "ok": 0})
        k["n"] += 1
        k["ok"] += r["ok"]
    wrong = [r["case_id"] for r in rows if r["result"]["route"] == "auto"
             and r["result"]["practitioner_id"] != r["true_practitioner_id"]]
    return {"cases": len(rows), "passed": sum(r["ok"] for r in rows), "wrong_automatic_matches": wrong,
            "failed": [r["case_id"] for r in rows if not r["ok"]], "by_type": kinds}, rows


def report(s: dict) -> str:
    a, e, c = s["answer_key"], s["extracted"], s["planted_cases"]

    def ids(x):
        return f"{len(x)}" + (f" ({', '.join(x)})" if x else "")

    def frac(n, d):
        return f"{n}/{d} ({n / d:.0%})" if d else "n/a"
    rows = [("Wrong automatic matches (target 0)", lambda d: ids(d["wrong_automatic_matches"])),
            ("Mismatches matched automatically (target 0)", lambda d: ids(d["mismatches_matched_automatically"])),
            ("Register-level cases sent to a person", lambda d: frac(d["register_level_cases"] - len(d["register_level_missed"]), d["register_level_cases"])),
            ("Forms sent with no register-level reason", lambda d: ids(d["sent_without_a_register_reason"])),
            ("Forms sent to a person", lambda d: frac(d["sent_to_person"], d["forms"])),
            *[(f"- {k}", lambda d, k=k: frac(*d["sent_to_person_by_set"][k])) for k in SETS],
            ("One person proposed, and it was the right one", lambda d: frac(*d["proposed_person_right"])),
            ("Practitioners matched automatically on one name plus workplace", lambda d: str(d["automatic_on_one_name"]))]
    L = [f"# Matching results: {s['run_id']}", "",
         f"Matcher `{s['match_version']}` (plain code, no API calls). Extraction run: `{s['extraction_run']}`.", "",
         "> **Caveat.** The notifications and the register are synthetic, and the errors in them were planted by code. "
         "The share sent to a person does not predict a real workload.", "",
         "## The 300 forms", "", "| Measure | Answer key | Claude's extraction |", "| --- | --- | --- |"]
    L += [f"| {t} | {f(a)} | {f(e)} |" for t, f in rows]
    L += ["", "Reasons (Claude's extraction, per practitioner; one can have several): "
          + ", ".join(f"{k} {v}" for k, v in e["reasons"].items()), "",
          "## Planted cases", "", f"{c['passed']} of {c['cases']} handled as expected. "
          f"Wrong automatic matches: {ids(c['wrong_automatic_matches'])}. Failed: {ids(c['failed'])}.", "",
          "| Case type | Should be | As expected |", "| --- | --- | --- |"]
    L += [f"| {k} | {v['expected']} | {v['ok']}/{v['n']} |" for k, v in c["by_type"].items()]
    return "\n".join(L) + "\n"


def run(run_id: str, extraction_run: str) -> dict:
    register = load_register()
    by_id = {r["practitioner_id"]: r for r in register}
    recs = [r for s in SETS for r in read_jsonl(C.NOTIFICATIONS_DIR / f"{s}.jsonl")]
    routes = json.loads(ROUTES.read_text(encoding="utf-8"))
    key = {r["notification_id"]: [
        {"name": m["name_as_written"], "workplace": m["workplace"], "registration_number": m["registration_number"],
         "profession": by_id[m["practitioner_id"]]["profession"] if m["practitioner_id"] else "Psychologist"}
        for m in r["practitioners"]] for r in recs}
    got = {r["notification_id"]: r["extraction"]["practitioners"]
           for r in read_jsonl(C.EVAL_RESULTS_DIR / extraction_run / "extractions.jsonl")}
    a, a_rows = score_forms(recs, key, register, routes)
    e, e_rows = score_forms(recs, got, register, routes)
    c, c_rows = score_cases(json.loads(CASES.read_text(encoding="utf-8")), register)
    s = {"run_id": run_id, "match_version": MATCH_VERSION, "extraction_run": extraction_run,
         "answer_key": a, "extracted": e, "planted_cases": c}
    d = C.EVAL_RESULTS_DIR / run_id
    d.mkdir(parents=True, exist_ok=True)
    (d / "scores.json").write_text(json.dumps(s, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (d / "report.md").write_text(report(s), encoding="utf-8")
    with open(d / "matches.jsonl", "w", encoding="utf-8") as f:
        for source, rows in (("answer_key", a_rows), ("extracted", e_rows), ("planted_cases", c_rows)):
            for r in rows:
                f.write(json.dumps({"source": source, **r}, ensure_ascii=False) + "\n")
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--extraction-run", required=True)
    a = ap.parse_args()
    print(report(run(a.run_id, a.extraction_run)))


if __name__ == "__main__":
    main()
