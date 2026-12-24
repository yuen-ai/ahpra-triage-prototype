"""Tests for the matching step (src/match). No API calls. Run: pytest -q tests/test_match.py"""
import json

import pytest

from src.match import cases
from src.match.match import load_register, match_form, match_one


def person(pid, first, last, profession="Nurse", state="NSW", work="Hill Clinic", pref="", number=None):
    return {"practitioner_id": pid, "first_name": first, "last_name": last, "preferred_name": pref,
            "profession": profession, "state": state, "practice_name": work,
            "registration_number": number or f"NMW99{pid[1:]:0>8}"}


@pytest.fixture()
def register(tmp_path):
    import csv
    rows = [person("P1", "Heather", "Rose"),
            person("P2", "Heather", "Rose", "Medical practitioner", "VIC", "Lake Hospital"),
            person("P3", "Jessica", "Moore", pref="Jess"),
            person("P4", "Vân", "Phạm", work="Bay Clinic"),
            person("P5", "Anna", "Moore", state="VIC", work="Lake Hospital"),
            person("P6", "Carl", "Stone", work="Bay Clinic")]
    path = tmp_path / "register.csv"
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
    return load_register(path)


def form(name, work=None, profession="Nurse", number=None):
    return {"name": name, "workplace": work, "profession": profession, "registration_number": number}


@pytest.mark.parametrize("p,state,outcome,reasons,first", [
    (form("Carl Stone", "Bay Clinic"), "NSW", "matched", [], "P6"),
    (form("Carl Stone"), "NSW", "matched", [], "P6"),                              # blank workplace, one person
    (form("Dr Stone", "Bay Clinic"), "NSW", "matched", [], "P6"),                  # surname only, one person there
    (form("Stone"), "NSW", "confirm", ["too_little_detail"], "P6"),                # surname and nothing else
    (form("Carl Stone", "Hill Clinic"), "NSW", "confirm", ["workplace_differs"], "P6"),
    (form("Carl Stone", "Bay Clinic"), "QLD", "confirm", ["state_differs"], "P6"),
    (form("Carl Stone", "Bay Clinic", "Midwife"), "NSW", "confirm", ["profession_differs"], "P6"),
    (form("Carl Stoen", "Bay Clinic"), "NSW", "confirm", ["name_differs"], "P6"),  # typo
    (form("Jess Moore", "Hill Clinic"), "NSW", "matched", [], "P3"),                  # preferred name on the register
    (form("Jessie Moore", "Hill Clinic"), "NSW", "confirm", ["name_differs"], "P3"),  # short name not listed
    ({**form("Carl Stone", "Bay Clinic"), "typed_profession": "Midwife"}, "NSW", "confirm", ["profession_differs"], "P6"),
    ({**form("Carl Stone", "Bay Clinic"), "typed_profession": "therapist"}, "NSW", "matched", [], "P6"),  # vague word
    (form("Van Pham", "Bay Clinic"), "NSW", "confirm", ["name_differs"], "P4"),     # accents left off
    (form("Heather Rose", "Hill Clinic"), "NSW", "matched", [], "P1"),             # workplace separates the pair
    (form("Heather Rose"), "NSW", "choose", ["more_than_one_person"], "P1"),       # state alone does not
    (form("Heather Rose", "Hill Clinic", "Medical practitioner"), "NSW", "confirm", ["profession_differs"], "P1"),
    (form("Carl Stone", "Bay Clinic", number="NMW9900000006"), "NSW", "matched", [], "P6"),
    (form("Carl Stone", "Bay Clinic", number="NMW9900000003"), "NSW", "confirm", ["name_differs", "workplace_differs"], "P3"),
    (form("Carl Stone", "Bay Clinic", number="NMW9999999999"), "NSW", "confirm", ["unmatched_registration"], "P6"),
    (form(None, number="NMW9900000006"), "NSW", "confirm", ["too_little_detail"], "P6"),
])
def test_rules(register, p, state, outcome, reasons, first):
    r = match_one(p, state, register)
    assert (r["outcome"], r["reasons"], r["candidates"][0]) == (outcome, reasons, first)
    assert (r["practitioner_id"] is not None) == (outcome == "matched")


def test_exact_workplace_beats_a_similar_one():
    register = load_register()
    r = match_one(form("Omar", "Allenville Private Hospital"), "WA", register)  # an Omar also works at Susanville
    assert (r["outcome"], r["practitioner_id"]) == ("matched", "P00884")


def test_nobody_fits(register):
    for p in (form("Zelda Quigg", "Bay Clinic"), form(None), form("Quigg")):
        r = match_one(p, "NSW", register)
        assert (r["outcome"], r["route"], r["candidates"]) == ("no_match", "person", [])


def test_form_is_automatic_only_if_everyone_is(register):
    good, bad = form("Carl Stone", "Bay Clinic"), form("Heather Rose")

    def fields(*professions):
        return {"before_you_begin": {"incident_state": "NSW"}, "practitioner": [{"profession": p} for p in professions]}
    assert match_form([good], fields("nurse"), register)["route"] == "auto"
    assert match_form([good], fields("doctor"), register)["route"] == "person"
    assert match_form([good, bad], fields("nurse", "nurse"), register)["route"] == "person"
    assert match_form([good], fields("nurse", "nurse"), register)["route"] == "person"  # one was not extracted
    assert match_form([], fields(), register)["route"] == "person"


def test_planted_cases():
    register = load_register()
    stored = json.loads(cases.OUT.read_text(encoding="utf-8"))
    assert stored == cases.build(register)
    for c in stored:
        r = match_one(c["practitioner"], c["state"], register)
        assert r["route"] == c["expected_route"], (c["case_id"], c["type"], r)
        if r["route"] == "auto":
            assert r["practitioner_id"] == c["true_practitioner_id"], c["case_id"]
