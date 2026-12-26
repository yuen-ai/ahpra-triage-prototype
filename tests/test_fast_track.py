"""Tests for the fast-track rule (src/score/fast_track.py). No API calls. Run: pytest -q tests/test_fast_track.py"""
import copy
from datetime import date

import pytest

from src.generate import config as C
from src.score.fast_track import decide, practitioner_in_doubt, triage

CLINICAL = "Treatment, communication and other clinical issues"
HIGH_RISK = ["Sexual boundaries", "Substance use", "Mental health", "Physical health", "Honesty", "Use or supply of medications"]


def reading(issue=CLINICAL, others=(), kind="voluntary", flag=False):
    return {"primary_issue": {"category": issue}, "other_issues": [{"category": c} for c in others],
            "notifier_type": kind, "needs_human_review": flag}


def who(state="VIC", coverage="full"):
    return {"state": state, "complaint_history_coverage": coverage}


def test_high_risk_list_is_the_design_docs():
    assert C.HIGH_RISK_ISSUES == set(HIGH_RISK)


@pytest.mark.parametrize("e,clean,people,quotes_ok,reasons", [
    (reading(), True, [(who(), 8)], True, []),
    (reading(), True, [(who(), 24)], True, []),
    (reading(), True, [(who(), 25)], True, ["score_over_threshold"]),
    (reading(), True, [(who(), 8), (who(), 30)], True, ["score_over_threshold"]),  # the highest score decides
    (reading(kind="mandatory"), True, [(who(), 8)], True, ["mandatory"]),
    (reading(others=["Honesty"]), True, [(who(), 8)], True, ["high_risk_issue"]),  # a secondary category counts
    (reading(flag=True), True, [(who(), 8)], True, []),  # a flag is for audit; it does not block
    (reading("Honesty", flag=True), True, [(who(), 8)], True, ["high_risk_issue"]),
    (reading(), False, [(who(), 8)], True, ["match_not_clean"]),
    (reading(), True, [], True, ["match_not_clean"]),
    (reading(), True, [(who(), 8)], False, ["quote_not_found"]),
    (reading(), True, [(who("NSW", "partial"), 8)], True, ["nsw_or_qld"]),
    (reading(), True, [(who(), 8), (who("QLD", "partial"), 8)], True, ["nsw_or_qld"]),
    *[(reading(c), True, [(who(), 8)], True, ["high_risk_issue"]) for c in HIGH_RISK],  # at the lowest score
])
def test_rule(e, clean, people, quotes_ok, reasons):
    assert decide(e, clean, people, quotes_ok) == reasons


@pytest.mark.parametrize("reason,detail,doubt", [
    ("practitioner_unclear", "Two people are described.", True),
    ("field_narrative_conflict", 'The practitioner name field says "Ann Lee", but the story says "Ann Low".', True),
    ("field_narrative_conflict", "The surname is spelled two ways.", True),
    ("field_narrative_conflict", "The role field says employer, but the story reads like a colleague.", False),
    ("date_unclear", "Two dates are listed but only one visit is described.", False),
])
def test_only_doubt_about_the_practitioner_blocks(reason, detail, doubt):
    flags = [{"reason": reason, "detail": detail}]
    assert practitioner_in_doubt(flags) == doubt
    assert decide({**reading(flag=True), "review_reasons": flags}, True, [(who(), 8)]) == (["practitioner_in_doubt"] if doubt else [])


def test_end_to_end():
    nurse = {"practitioner_id": "P1", "registration_number": "NMW9900000001", "profession": "Nurse", "specialty": "",
             "subtype": "Registered nurse", "sex": "F", "age_band": "26-35", "remoteness": "Major city", "state": "VIC",
             "complaint_history_coverage": "full", "_first": "carl", "_last": "stone", "_pref": "", "_work": "bay clinic"}
    fields = {"before_you_begin": {"incident_state": "VIC"},
              "practitioner": [{"name": "Carl Stone", "profession": "nurse", "workplace": "Bay Clinic"}],
              "incident": {"what_happened": "He did not explain my results."}}
    e = {"practitioners": [{"name": "Carl Stone", "name_quote": "Carl Stone", "profession": "Nurse", "profession_quote": "nurse",
                            "workplace": "Bay Clinic", "workplace_quote": "Bay Clinic", "registration_number": None,
                            "registration_number_quote": None}],
         "primary_issue": {"category": CLINICAL, "quote": "did not explain my results"}, "other_issues": [],
         "incident_dates": [], "notifier_type": "voluntary", "needs_human_review": False}
    on = date(2025, 8, 1)
    ok = triage(fields, e, on, [nurse], {})
    assert (ok["route"], ok["scores"]["P1"]["score"]) == ("fast_track", 12)
    flag = {"reason": "date_unclear", "detail": "two dates, one visit"}
    flagged = triage(fields, {**e, "needs_human_review": True, "review_reasons": [flag]}, on, [nurse], {})
    assert (flagged["route"], flagged["flags"], ok["flags"]) == ("fast_track", [flag], [])
    invented = copy.deepcopy(e)
    invented["primary_issue"]["quote"] = "never explained anything"
    assert triage(fields, invented, on, [nurse], {})["reasons"] == ["quote_not_found"]
    many = {"P1": [(date(2021, 1, k), CLINICAL) for k in range(1, 8)]}
    assert triage(fields, e, on, [nurse], many)["route"] == "fast_track"  # 4 + 15 + 2 = 21
    many["P1"].append((date(2025, 7, 1), "Honesty"))
    assert triage(fields, e, on, [nurse], many)["reasons"] == ["score_over_threshold"]  # 29
    assert triage(fields, None, on, [nurse], {})["reasons"] == ["no_extraction"]
    wrong_field = copy.deepcopy(fields)
    wrong_field["practitioner"][0]["profession"] = "doctor"
    assert "match_not_clean" in triage(wrong_field, e, on, [nurse], {})["reasons"]
