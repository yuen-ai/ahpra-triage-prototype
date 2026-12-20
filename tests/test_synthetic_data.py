"""Validation for the synthetic data. Run: pytest -q

These tests read the generated files and make no API calls. The summary-fact test relies
on the fact_check that check.py stored for the current text of each record.
"""
import json
import re

import pandas as pd
import pytest

from src.generate import config as C
from src.generate import check, history, notifications, practitioners

SETS = ["representative", "hard_cases", "stress_test"]
REG = re.compile(r"\b([A-Z]{3})(\d{10})\b")


@pytest.fixture(scope="module")
def pracs():
    return pd.read_csv(C.PRACTITIONERS_CSV, dtype=str, keep_default_na=False)


@pytest.fixture(scope="module")
def hist():
    return pd.read_csv(C.HISTORY_CSV, dtype=str, keep_default_na=False)


@pytest.fixture(scope="module")
def notes():
    return {s: notifications.read_jsonl(C.NOTIFICATIONS_DIR / f"{s}.jsonl") for s in SETS}


# 1. Row counts and voluntary/mandatory ratio per set
def test_row_counts(pracs, notes):
    assert len(pracs) == C.N_PRACTITIONERS
    assert pracs.practitioner_id.is_unique and pracs.registration_number.is_unique
    assert len(notes["representative"]) == 100
    assert 13 <= len(notes["hard_cases"]) <= 17
    assert 28 <= len(notes["stress_test"]) <= 32


def test_mandatory_ratio(notes):
    def share(s):
        return sum(r["notifier_type"] == "mandatory" for r in notes[s]) / len(notes[s])
    assert 0.08 <= share("representative") <= 0.10          # about 9%
    assert share("stress_test") >= 0.4                       # weighted to mandatory
    assert sum(r["high_risk_issue"] for r in notes["stress_test"]) / len(notes["stress_test"]) >= 0.6
    for s in SETS:
        assert {r["notifier_type"] for r in notes[s]} <= {"voluntary", "mandatory"}


# 2. Every practitioner_id exists, except deliberate nulls
def test_ids_exist(pracs, hist, notes):
    ids = set(pracs.practitioner_id)
    assert set(hist.practitioner_id) <= ids
    for s in SETS:
        for r in notes[s]:
            for p in r["practitioners"]:
                if p["practitioner_id"] is None:
                    assert "practitioner_not_registered" in r["hard_case_types"], r["notification_id"]
                else:
                    assert p["practitioner_id"] in ids, r["notification_id"]


def test_related_complaints_link_to_history(hist, notes):
    by_id = hist.set_index("complaint_id")
    for s in SETS:
        for r in notes[s]:
            if "refers_to_earlier_incident" in r["hard_case_types"]:
                row = by_id.loc[r["related_complaint_id"]]
                assert row.practitioner_id == r["practitioners"][0]["practitioner_id"]
            else:
                assert r["related_complaint_id"] is None


# 3. Every hard-case type appears at least once
def test_hard_case_types(notes):
    seen = {t for r in notes["hard_cases"] for t in r["hard_case_types"]}
    assert seen == set(C.HARD_CASE_TYPES), set(C.HARD_CASE_TYPES) - seen


def test_hard_cases_are_planted(pracs, notes):
    p = pracs.set_index("practitioner_id")
    for r in notes["hard_cases"]:
        m, kinds = r["practitioners"][0], set(r["hard_case_types"])
        pr = p.loc[m["practitioner_id"]] if m["practitioner_id"] else None
        if "typo_in_name" in kinds:
            assert pr.last_name not in m["name_as_written"]
        if "nickname_only" in kinds:
            assert m["name_as_written"].startswith(pr.preferred_name) and pr.first_name not in m["name_as_written"]
        if "wrong_registration_number" in kinds:
            assert m["registration_number"] and m["registration_number"] not in set(pracs.registration_number)
        if "missing_registration_number" in kinds:
            assert m["registration_number"] is None
        if "same_name_ambiguity" in kinds:
            assert pr.duplicate_name_group != ""
        if "multiple_practitioners" in kinds:
            assert len(r["practitioners"]) >= 2
        if "notifier_is_employer" in kinds:
            assert r["notifier_role"] == "employer"
        if "nsw_or_qld_practitioner" in kinds:
            assert pr.state in C.PARTIAL_COVERAGE_STATES
        if "practitioner_not_registered" in kinds:
            assert not ((pracs.first_name + " " + pracs.last_name) == m["name_as_written"]).any()


def test_text_does_not_undo_planted_names(pracs, notes):
    """The writer must not 'fix' a typo, expand a nickname, or add the missing surname."""
    p = pracs.set_index("practitioner_id")
    for r in notes["hard_cases"]:
        m, kinds, t = r["practitioners"][0], set(r["hard_case_types"]), r["text"]
        if not m["practitioner_id"]:
            continue
        pr = p.loc[m["practitioner_id"]]
        if "typo_in_name" in kinds:
            assert pr.last_name not in t, r["notification_id"]
        if "nickname_only" in kinds:
            assert pr.first_name not in t, r["notification_id"]
        if "first_name_and_clinic_only" in kinds:
            assert pr.last_name not in t, r["notification_id"]


def test_duplicate_names(pracs):
    groups = pracs[pracs.duplicate_name_group != ""].groupby("duplicate_name_group")
    assert len(groups) == 10
    for _, g in groups:
        assert len(g) == 2 and g.first_name.nunique() == 1 and g.last_name.nunique() == 1


# 4. All registration numbers start with 99 (register, truth records and texts)
def test_registration_numbers_start_99(pracs, notes):
    assert pracs.registration_number.str.fullmatch(r"[A-Z]{3}99\d{8}").all()
    for s in SETS:
        for r in notes[s]:
            for p in r["practitioners"]:
                if p["registration_number"]:
                    assert re.fullmatch(r"[A-Z]{3}99\d{8}", p["registration_number"])
            for _, digits in REG.findall(r["text"]):
                assert digits.startswith("99"), r["notification_id"]


# 5. Each summary_fact is reflected in its text (stored Claude check + code checks)
def test_summary_facts_reflected(notes):
    failures = []
    for s in SETS:
        for r in notes[s]:
            fc = r.get("fact_check")
            ok = (fc and fc["passed"] and fc["text_hash"] == check.text_hash(r["text"])
                  and len(fc["facts_present"]) == len(r["summary_facts"]) and all(fc["facts_present"]))
            problems = check.code_checks(r)
            if not ok or problems:
                failures.append((r["notification_id"], problems or (fc or {}).get("problems")))
    assert not failures, failures


def test_generation_metadata(notes):
    for s in SETS:
        for r in notes[s]:
            g = r["generation"]
            assert g["model"] and g["prompt_version"] == C.TEXT_PROMPT_VERSION and g["generation_date"]
            assert 3 <= len(r["summary_facts"]) <= 6


def test_spelling_ahpra(notes):
    for s in SETS:
        for r in notes[s]:
            assert "AHPRA" not in r["text"]


# 6. The same seed produces identical structured data
def test_same_seed_same_data(pracs, hist):
    p1 = practitioners.build_practitioners(C.SEED)
    p2 = practitioners.build_practitioners(C.SEED)
    pd.testing.assert_frame_equal(p1, p2)

    full1, held1, _ = history.build_history(p1, C.SEED)
    full2, held2, _ = history.build_history(p2, C.SEED)
    pd.testing.assert_frame_equal(full1, full2)

    n1 = notifications.build_notifications(p1, C.SEED)
    n2 = notifications.build_notifications(p2, C.SEED)
    assert n1 == n2

    # ... and matches what is on disk
    on_disk = history.apply_registration_status(p1, full1).astype(str)
    pd.testing.assert_frame_equal(on_disk.reset_index(drop=True), pracs.reset_index(drop=True))
    pd.testing.assert_frame_equal(held1.astype(str), hist)
    for s in SETS:
        disk = notifications.read_jsonl(C.NOTIFICATIONS_DIR / f"{s}.jsonl")
        assert [{k: r[k] for k in n1[s][0]} for r in disk] == n1[s]


def test_different_seed_differs():
    a = practitioners.build_practitioners(C.SEED)
    b = practitioners.build_practitioners(C.SEED + 1)
    assert not a.equals(b)
