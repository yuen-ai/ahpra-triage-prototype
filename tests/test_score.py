"""Tests for the PRONE-HP scorer (src/score). No API calls. Run: pytest -q tests/test_score.py"""
import csv
from datetime import date

import pandas as pd
import pytest

from src.generate import config as C
from src.generate.history import approx_points
from src.score.evaluate import by_practitioner
from src.score.prone_hp import score

CLINICAL = "Treatment, communication and other clinical issues"

# Typed out again from Table 2 of the paper, so a slip in config.py cannot hide.
PAPER_PROFESSIONS = {
    "General practice": 14, "Surgery": 16, "Obstetrics and gynaecology": 17, "Physician": 13, "Psychiatry": 17,
    "Anaesthesia": 10, "Radiology": 11, "Emergency and ICU": 10, "Non-clinical": 9, "Non-specialist": 12,
    "Registered nurse": 4, "Enrolled nurse": 4, "Midwife": 0, "Dentist or dental prosthetist": 15,
    "Other dental practitioner": 7, "Psychologist": 11, "Pharmacist": 10,
    "Aboriginal and Torres Strait Islander health practitioner": 9, "Chinese medicine practitioner": 7,
    "Chiropractor": 11, "Medical radiation practitioner": 0, "Occupational therapist": 2, "Optometrist": 7,
    "Osteopath": 6, "Physiotherapist": 3, "Podiatrist": 9}
PAPER_ISSUES = {
    "Physical health": 3, "Mental health": 7, "Substance use": 9, "Records and reports": 3,
    "Use or supply of medications": 5, "Honesty": 8, "Fees and servicing": 3, "Interpersonal behaviour": 3,
    "Sexual boundaries": 5, "Compliance with conditions": 2, "Other conduct issues": 4, "Prescribing or dispensing": 3,
    "Procedures": 3, CLINICAL: 2}


def person(profession="Midwife", specialty="", subtype="", sex="F", age="26-35", place="Major city", coverage="full"):
    return {"profession": profession, "specialty": specialty, "subtype": subtype, "sex": sex, "age_band": age,
            "remoteness": place, "complaint_history_coverage": coverage}


def test_points_match_the_paper():
    assert {p[1] or p[0]: p[4] for p in C.PROFESSIONS} == PAPER_PROFESSIONS
    assert {i[1]: i[4] for i in C.ISSUES} == PAPER_ISSUES
    assert C.SEX_POINTS == {"F": 0, "M": 2}
    assert [b[5] for b in C.AGE_BANDS] == [0, 0, 3, 4, 4, 4]
    assert [r[3] for r in C.REMOTENESS] == [0, 1, 2]
    assert [C.PRIOR_COMPLAINTS[k][1] for k in range(8)] == [0, 6, 8, 10, 12, 12, 12, 15]


ON = date(2025, 8, 10)


@pytest.mark.parametrize("who,history,current,expected", [
    (person(), [], None, 0),                                       # lowest possible
    (person(), [], CLINICAL, 8),                                   # first complaint: 6 + 2
    # surgeon 16, male 2, 46-55 4, regional 1, two earlier 8, recent Honesty 8
    (person("Medical practitioner", "Surgery", sex="M", age="46-55", place="Inner/outer regional"),
     [(date(2021, 1, 1), CLINICAL), (date(2025, 1, 1), "Honesty")], None, 39),
    (person(), [(date(2025, 1, 1), CLINICAL)], CLINICAL, 10),      # same issue twice counts once: 8 + 2
    (person(), [(date(2025, 1, 1), "Procedures")], CLINICAL, 13),  # different issues add: 8 + 3 + 2
    (person(), [(date(2024, 8, 10), "Honesty")], None, 14),        # exactly a year ago is in the past year
    (person(), [(date(2024, 8, 9), "Honesty")], None, 6),          # a day more is not
    (person(), [(ON, "Honesty"), (date(2025, 9, 1), "Honesty")], None, 0),  # same day or later is not history
    (person(), [(date(2021, 1, k), CLINICAL) for k in range(1, 10)], None, 15),  # capped at 7 or more
])
def test_worked_examples(who, history, current, expected):
    r = score(who, history, ON, current)
    assert r["score"] == expected == sum(r["points"].values())


def test_leap_day_and_notes():
    assert score(person(), [(date(2023, 2, 28), "Honesty")], date(2024, 2, 29), None)["score"] == 14
    assert score(person(coverage="partial"), [], ON, None)["history_incomplete"]
    assert [score(p, [], ON, None)["accuracy_for_profession"] for p in (
        person("Medical practitioner", "Surgery"), person("Psychologist"), person(),
        person("Dental practitioner", subtype="Dentist or dental prosthetist"),
        person("Dental practitioner", subtype="Other dental practitioner"))] == ["good", "moderate", "limited", "good", "limited"]


def test_whole_register_agrees_with_the_generator():
    """A second, separately written calculation (used only to balance the sample) gives the same scores."""
    pracs = pd.read_csv(C.PRACTITIONERS_CSV, dtype=str, keep_default_na=False)
    held = pd.read_csv(C.HISTORY_CSV, dtype=str, keep_default_na=False)
    with open(C.HISTORY_CSV, encoding="utf-8", newline="") as f:
        history = by_practitioner(csv.DictReader(f))
    mine = [score(p, history.get(p["practitioner_id"], []), C.REFERENCE_DATE, None)["score"] for p in pracs.to_dict("records")]
    assert mine == approx_points(pracs, held).tolist()
