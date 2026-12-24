"""Design doc step 8 (first half): the PRONE-HP score, as published. Plain code, no API calls.

Points: Spittal, Bismark & Studdert 2019, Table 2 (held in src/generate/config.py, checked
against the paper by tests/test_score.py). The score predicts another complaint within two
years. It is complaint risk, not risk of harm.

From the paper:
  prior complaints   total accumulated, 0 to 7 or more
  complaint issue    14 yes/no look-backs: any complaint with that primary issue in the past
                     year. Each issue counts once; different issues add up
  recalculated       "each time a new complaint is lodged"
Project choices, not from the paper:
  age                the paper bands age in 2010; the same bands are used for age on 1 July 2025
  current complaint  the paper does not say outright whether the complaint just lodged counts as
                     a prior complaint, so callers choose: pass its issue to count it, or None
  history            what Ahpra holds, from July 2020. Most NSW and Queensland complaints are
                     missing, so those scores are a minimum (history_incomplete)
"""
from __future__ import annotations

from datetime import date

from src.generate import config as C

SCORE_VERSION = "prone-hp-v1"
_PROFESSION = {(p[0], p[1]): p[4] for p in C.PROFESSIONS}
_AGE = {b[0]: b[5] for b in C.AGE_BANDS}
_REMOTENESS = {r[0]: r[3] for r in C.REMOTENESS}
_ISSUE = {i[1]: i[4] for i in C.ISSUES}

# How far the paper trusts the score for each profession [Table 3 and discussion]
_GOOD = {"Medical practitioner", "Dentist or dental prosthetist"}
_MODERATE = {"Chiropractor", "Psychologist", "Pharmacist", "Podiatrist"}


def year_before(d: date) -> date:
    return d.replace(year=d.year - 1, day=28 if (d.month, d.day) == (2, 29) else d.day)


def score(practitioner: dict, history: list[tuple[date, str]], on: date, current_issue: str | None) -> dict:
    """practitioner: a register row. history: (date received, issue) of every complaint held.
    on: the day the new complaint was received; only earlier complaints count as history.
    current_issue: the new complaint's primary issue to count it, or None to leave it out."""
    key = practitioner["specialty"] if practitioner["profession"] == "Medical practitioner" else practitioner["subtype"]
    before = [(d, i) for d, i in history if d < on]
    recent = {i for d, i in before if d >= year_before(on)}
    count = len(before)
    if current_issue is not None:
        recent, count = recent | {current_issue}, count + 1
    parts = {
        "profession": _PROFESSION[(practitioner["profession"], key)],
        "sex": C.SEX_POINTS[practitioner["sex"]],
        "age": _AGE[practitioner["age_band"]],
        "location": _REMOTENESS[practitioner["remoteness"]],
        "prior_complaints": C.PRIOR_COMPLAINTS[min(count, 7)][1],
        "recent_issues": sum(_ISSUE[i] for i in recent),
    }
    trust = ("good" if practitioner["profession"] in _GOOD or key in _GOOD
             else "moderate" if practitioner["profession"] in _MODERATE else "limited")
    return {"score": sum(parts.values()), "points": parts, "complaints_counted": count,
            "recent_issues": sorted(recent), "accuracy_for_profession": trust,
            "history_incomplete": practitioner["complaint_history_coverage"] == "partial"}
