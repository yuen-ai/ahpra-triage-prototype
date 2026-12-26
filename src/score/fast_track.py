"""Design doc step 8 (second half): the fast-track rule, and the pipeline from extraction to route.
Plain code, no API calls.

A form is fast-tracked only if every check passes (decided 24 Dec 2026, changed 26 Dec 2026, docs/design.md). Any
failure, or anything missing, sends it to a person:
  high_risk_issue      any high-risk category, primary or not, whatever the score
  mandatory            any mandatory notification, whatever the score
  score_over_threshold PRONE-HP above MAX_SCORE for any practitioner, counting the new complaint
  match_not_clean      the matcher did not match every practitioner automatically
  practitioner_in_doubt Claude flagged doubt about who the practitioner is
  quote_not_found      a supporting quote is not word for word in the form
  nsw_or_qld           Ahpra does not hold most complaints from these states
  no_extraction        the extraction failed
Claude's other flags (a vague date, a role that does not add up) do not block the fast track: they are returned as `flags` and listed for audit (src/score/audit.py).
Not checked yet: that repeated extractions of the same form agree (design doc, consistency).
"""
from __future__ import annotations

import re
from datetime import date

from src.extract.score import form_strings, issues_of, quotes, ws
from src.generate import config as C
from src.match.match import match_form
from src.score.prone_hp import score

RULE_VERSION = "fast-track-v3"  # v2: Claude's flags are for audit and do not block; v3: except doubt about the practitioner
# "Never above a 25% chance of another complaint within two years." From the paper's published
# survival model, a score of 24 is about 19% and 26 about 26%. 25 is about 22%, but the paper
# groups it with 26-29, where 30-33% had another complaint, so the cut-off is 24.
MAX_SCORE = 24


def practitioner_in_doubt(flags: list[dict]) -> bool:
    """A wrong name can mean the wrong person's history is scored. extract-v3 has no separate reason for
    a name conflict, so it is found from Claude's wording; when unsure this errs towards a person."""
    return any(f["reason"] == "practitioner_unclear" or re.search(r"\b(sur)?names?\b|\bspel", f["detail"], re.I) for f in flags)


def decide(extraction: dict, clean_match: bool, practitioners: list[tuple[dict, int]], quotes_ok: bool = True) -> list[str]:
    """Reasons the form must go to a person; an empty list means fast-track.
    practitioners: (register row, PRONE-HP score) for each practitioner on the form."""
    _, categories = issues_of(extraction)
    checks = {
        "high_risk_issue": bool(set(categories) & C.HIGH_RISK_ISSUES),
        "mandatory": extraction["notifier_type"] != "voluntary",
        "score_over_threshold": any(s > MAX_SCORE for _, s in practitioners),
        "match_not_clean": not clean_match or not practitioners,
        "practitioner_in_doubt": practitioner_in_doubt(extraction.get("review_reasons", [])),
        "quote_not_found": not quotes_ok,
        "nsw_or_qld": any(r["state"] in C.PARTIAL_COVERAGE_STATES or r["complaint_history_coverage"] != "full"
                          for r, _ in practitioners),
    }
    return [k for k, failed in checks.items() if failed]


def triage(fields: dict, extraction: dict | None, received: date, register: list[dict], history: dict) -> dict:
    """fields: the form as submitted. extraction: Claude's reading of it. history: practitioner_id ->
    [(date, issue)] as held by Ahpra. Scores are given for matched practitioners only."""
    if not extraction:
        return {"route": "person", "reasons": ["no_extraction"], "match": None, "scores": {}, "flags": []}
    match = match_form(extraction["practitioners"], fields, register)
    rows = {r["practitioner_id"]: r for r in register}
    primary, _ = issues_of(extraction)
    scores = {p["practitioner_id"]: score(rows[p["practitioner_id"]], history.get(p["practitioner_id"], []), received, primary)
              for p in match["practitioners"] if p["route"] == "auto"}
    text = [ws(s) for s in form_strings(fields)]
    quotes_ok = all(any(ws(q) in t for t in text) for q in quotes(extraction))
    reasons = decide(extraction, match["route"] == "auto", [(rows[i], s["score"]) for i, s in scores.items()], quotes_ok)
    return {"route": "person" if reasons else "fast_track", "reasons": reasons, "match": match, "scores": scores,
            "flags": extraction.get("review_reasons", [])}
