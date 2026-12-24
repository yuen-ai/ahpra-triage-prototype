"""Which notifications should go to a person (decisions of 23 and 24 Dec 2026, docs/design.md).

Worked out from what each form actually says plus the register, not from the planted
hard-case type alone. Each record gets route "person" or "auto" and its reasons:

  Form level (the extraction step can and should flag these):
    field_narrative_conflict  a structured field disagrees with what_happened: a planted
                              field_narrative_mismatch; a planted wrong profession in the field
                              while the narrative states the true one; or an incident date in
                              the dates field that the narrative was never given
  Register level (for the matching step, design doc step 7; not using the matcher's own code):
    no_register_match         the named practitioner is not on the register
    unmatched_registration    the registration number given matches no one
    ambiguous_match           two or more register entries fit the name and any workplace given
                              (state and profession never separate two people)
    register_mismatch         the name (typos and short names included), workplace, state or
                              profession on the form differs from the register
    too_little_detail         one name only and no workplace or registration number

Output: evals/labels/expected_routes.json. Run: python -m src.extract.expected_routes
"""
from __future__ import annotations

import json
import re
from datetime import date

import pandas as pd

from src.generate import config as C
from src.generate import scenarios as S
from src.generate.notifications import fmt, read_jsonl

SETS = ["representative", "hard_cases", "stress_test"]
FORM_LEVEL = {"field_narrative_conflict"}
REGISTER_LEVEL = {"no_register_match", "unmatched_registration", "ambiguous_match", "register_mismatch",
                  "too_little_detail"}

# Everyday profession words -> registered profession. A wrong profession in the form is a
# conflict only when both words name registered professions and they differ ("surgeon" vs
# "GP" is not: both are medical practitioners). Vague or unregistered words ("therapist",
# "counsellor", "carer", "dental nurse") contradict nothing and are left out.
_SPECIALTIES = {p[1] for p in C.PROFESSIONS if p[0] == "Medical practitioner"}
LAY_TO_PROFESSION = {lay: "Medical practitioner" if key in _SPECIALTIES else key
                     for key, lays in S.LAY_PROFESSION.items() for lay in lays}
LAY_TO_PROFESSION.update({"specialist": "Medical practitioner", "surgeon": "Medical practitioner",
                          "orthodontist": "Dental practitioner"})
OUT = C.ROOT / "evals" / "labels" / "expected_routes.json"


def strip_title(name: str) -> str:
    return name[3:] if name.startswith("Dr ") else name


def unnoticed_profession(f: dict, k: int) -> str | None:
    """The wrong registered profession typed for practitioner k, if the narrative never corrects it."""
    for e in f["planted_errors"]:
        if e["type"] == "wrong_profession" and e["field"] == f"practitioner[{k}].profession":
            typed, true = LAY_TO_PROFESSION.get(e["typed_value"]), LAY_TO_PROFESSION.get(e["true_value"])
            narrative = f["fields"]["incident"]["what_happened"] or ""
            if typed and typed != true and not re.search(rf"\b{re.escape(e['true_value'])}\b", narrative, re.I):
                return typed
    return None


def mismatches(m: dict, state: str, profession: str | None, row) -> list[str]:
    """Details on the form that differ from the practitioner's own register entry."""
    names = f"{row.first_name} {row.last_name}".split(" ")
    out = [] if all(w in names for w in strip_title(m["name_as_written"]).split(" ")) else ["name"]
    if m["workplace"] and m["workplace"] != row.practice_name:
        out.append("workplace")
    if state and state != row.state:
        out.append("state")
    if profession and profession != row.profession:
        out.append("profession")
    return out


def candidates(m: dict, register: pd.DataFrame) -> pd.DataFrame:
    """Register rows that fit the name, and the workplace if one is given."""
    name = strip_title(m["name_as_written"])
    parts = name.split(" ")
    reg = register
    if len(parts) >= 2:
        first, last = parts[0], " ".join(parts[1:])
        reg = reg[(reg.last_name == last) & ((reg.first_name == first) | (reg.preferred_name == first))]
    else:  # a first name only: needs the workplace to narrow it
        reg = reg[(reg.first_name == name) | (reg.preferred_name == name) | (reg.last_name == name)]
    if m["workplace"]:
        reg = reg[reg.practice_name == m["workplace"]]
    return reg


def routes() -> dict:
    register = pd.read_csv(C.PRACTITIONERS_CSV, dtype=str, keep_default_na=False)
    by_id = register.set_index("practitioner_id")
    regs = set(register.registration_number)
    out = {}
    for s in SETS:
        for r in read_jsonl(C.NOTIFICATIONS_DIR / f"{s}.jsonl"):
            reasons = []
            f = r["form"]
            if "field_narrative_mismatch" in f["hard_case_types"]:
                reasons.append({"reason": "field_narrative_conflict", "detail": "planted field_narrative_mismatch"})
            facts = " ".join(r["summary_facts"])
            unstated = [d for d in r["incident_dates"] if fmt(date.fromisoformat(d)) not in facts]
            if unstated and f["fields"]["incident"]["dates"]:
                reasons.append({"reason": "field_narrative_conflict",
                                "detail": f"dates field includes {unstated}, which the narrative was not given"})
            narrative = f["fields"]["incident"]["what_happened"] or ""
            for e in f["planted_errors"]:
                typed, true = LAY_TO_PROFESSION.get(e["typed_value"]), LAY_TO_PROFESSION.get(e["true_value"])
                if (e["type"] == "wrong_profession" and typed and true and typed != true
                        and re.search(rf"\b{re.escape(e['true_value'])}\b", narrative, re.I)):
                    reasons.append({"reason": "field_narrative_conflict",
                                    "detail": f'profession field "{e["typed_value"]}", narrative says "{e["true_value"]}"'})
            state = f["fields"]["before_you_begin"]["incident_state"]
            for k, m in enumerate(r["practitioners"]):
                if m["practitioner_id"] is None:
                    reasons.append({"reason": "no_register_match", "detail": f'"{m["name_as_written"]}" is not on the register'})
                    continue
                diff = mismatches(m, state, unnoticed_profession(f, k), by_id.loc[m["practitioner_id"]])
                if diff:
                    reasons.append({"reason": "register_mismatch",
                                    "detail": f'"{m["name_as_written"]}": {", ".join(diff)} differs from the register'})
                if m["registration_number"]:
                    if m["registration_number"] not in regs:
                        reasons.append({"reason": "unmatched_registration",
                                        "detail": f'{m["registration_number"]} matches no one'})
                    continue  # a valid number identifies the practitioner
                c = candidates(m, register)
                if len(c) >= 2:
                    reasons.append({"reason": "ambiguous_match",
                                    "detail": f'"{m["name_as_written"]}" fits {len(c)} register entries: {sorted(c.practitioner_id)}'})
                elif " " not in strip_title(m["name_as_written"]) and not m["workplace"]:
                    reasons.append({"reason": "too_little_detail", "detail": f'only "{m["name_as_written"]}" is given'})
            out[r["notification_id"]] = {"set": s, "route": "person" if reasons else "auto", "reasons": reasons,
                                         "hard_case_types": r["hard_case_types"]}
    return out


def main():
    res = routes()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
    person = {k: v for k, v in res.items() if v["route"] == "person"}
    print(f"{len(person)} of {len(res)} should go to a person -> {OUT.relative_to(C.ROOT)}")
    for k, v in person.items():
        print(f"  {k} [{v['set']}] {', '.join(x['reason'] for x in v['reasons'])}: "
              + "; ".join(x["detail"] for x in v["reasons"]) + f"  (planted: {', '.join(v['hard_case_types']) or 'none'})")
    # same-name planted cases that the form now resolves
    resolved = [k for k, v in res.items() if "same_name_ambiguity" in v["hard_case_types"]
                and not any(x["reason"] == "ambiguous_match" for x in v["reasons"])]
    print(f"same_name_ambiguity cases the form resolves (workplace or registration number): {resolved}")


if __name__ == "__main__":
    main()
