"""Tests for the online-form rendering (render_channels.py). Run: pytest -q

These read the generated files and make no API calls. The facts test relies on the
fact_check that render_channels stored for the current narrative of each form.
"""
import copy
import re

import pandas as pd
import pytest

from src.generate import config as C
from src.generate import notifications, practitioners, render_channels as RC
from src.generate.check import text_hash

SETS = ["representative", "hard_cases", "stress_test"]
REG = re.compile(r"\b[A-Z]{3}\d{10}\b")
TRUTH_KEYS = ["notification_id", "set", "notifier_type", "notifier_role", "date_received", "incident_dates",
              "practitioners", "issue_categories", "summary_facts", "hard_case_types", "related_complaint_id",
              "high_risk_issue", "sampling_band"]


@pytest.fixture(scope="module")
def pracs():
    return pd.read_csv(C.PRACTITIONERS_CSV, dtype=str, keep_default_na=False)


@pytest.fixture(scope="module")
def notes():
    return {s: notifications.read_jsonl(C.NOTIFICATIONS_DIR / f"{s}.jsonl") for s in SETS}


def all_recs(notes):
    return [r for s in SETS for r in notes[s]]


def narrative(r):
    return r["form"]["fields"]["incident"]["what_happened"] or ""


# 1. Every truth record has exactly one rendered channel, plus the legacy text
def test_one_channel_each(notes):
    for r in all_recs(notes):
        assert r["channel"] == "online_form", r["notification_id"]
        assert r["form"]["form_model_version"] == C.FORM_MODEL_VERSION
        assert list(r["form"]["fields"]) == RC.FORM_SECTIONS
        assert narrative(r) and r["legacy_text"], r["notification_id"]
        assert len(r["form"]["fields"]["practitioner"]) == len(r["practitioners"])


def test_truth_records_unchanged(notes):
    rebuilt = notifications.build_notifications(practitioners.build_practitioners(C.SEED), C.SEED)
    for s in SETS:
        assert [{k: r[k] for k in TRUTH_KEYS} for r in notes[s]] == rebuilt[s], s


# 2. Each summary_fact is reflected in the form (fields or narrative)
def test_summary_facts_reflected(notes):
    failures = []
    for r in all_recs(notes):
        fc = r["form"].get("fact_check")
        ok = (fc and fc["passed"] and fc["text_hash"] == text_hash(narrative(r))
              and len(fc["facts_present"]) == len(r["summary_facts"]) and all(fc["facts_present"]))
        problems = RC.code_checks(r)
        if not ok or problems:
            failures.append((r["notification_id"], problems or (fc or {}).get("problems")))
    assert not failures, failures


def test_form_generation_metadata(notes):
    for r in all_recs(notes):
        g = r["form"]["generation"]
        assert g["prompt_version"] == C.FORM_TEXT_PROMPT_VERSION
        assert g["writer_requested"] == r["legacy_generation"]["writer_requested"]   # same writer as the legacy text
        assert "AHPRA" not in narrative(r)


# 3. Planted hard-case perturbations survive rendering, in the structured fields
def test_hard_cases_survive_in_fields(pracs, notes):
    p = pracs.set_index("practitioner_id")
    register_names = set(pracs.first_name + " " + pracs.last_name)
    for r in all_recs(notes):
        kinds, m = set(r["hard_case_types"]), r["practitioners"][0]
        f = r["form"]["fields"]
        field = f["practitioner"][0]
        pr = p.loc[m["practitioner_id"]] if m["practitioner_id"] else None
        mismatch = "field_narrative_mismatch" in r["form"]["hard_case_types"]
        if "typo_in_name" in kinds:
            assert field["name"] == m["name_as_written"] and pr.last_name not in field["name"]
        if "nickname_only" in kinds:
            assert field["name"].startswith(pr.preferred_name) and pr.first_name not in field["name"]
        if "first_name_and_clinic_only" in kinds:
            assert pr.last_name not in field["name"] and field["workplace"] == pr.practice_name
        if "missing_registration_number" in kinds:
            assert field["registration_number"] in [""] + RC.DONT_KNOW
        if "wrong_registration_number" in kinds:
            assert field["registration_number"] == m["registration_number"] != pr.registration_number
        if "same_name_ambiguity" in kinds and not mismatch:
            assert field["name"] == f"{pr.first_name} {pr.last_name}"
        if "multiple_practitioners" in kinds:
            assert len(f["practitioner"]) >= 2
        if "notifier_is_employer" in kinds:
            assert f["about_you"]["your_role"] == RC.ROLE_OPTION["employer"]
        if "nsw_or_qld_practitioner" in kinds:
            assert f["before_you_begin"]["incident_state"] in C.PARTIAL_COVERAGE_STATES
        if "practitioner_not_registered" in kinds:
            assert field["name"] not in register_names
        if "refers_to_earlier_incident" in kinds:
            assert f["incident"]["has_this_been_raised_elsewhere"]["raised_already"] == "Yes"
        # every hard case also keeps its planted name in the narrative
        for mm in r["practitioners"]:
            assert mm["name_as_written"] in narrative(r), r["notification_id"]


# 4. Every field_narrative_mismatch record really has a mismatch
def test_field_narrative_mismatch(notes):
    recs = [r for r in all_recs(notes) if "field_narrative_mismatch" in r["form"]["hard_case_types"]]
    assert len(recs) >= 6
    for r in recs:
        errs = [e for e in r["form"]["planted_errors"] if e["type"] == "field_narrative_mismatch"]
        assert len(errs) == 1, r["notification_id"]
        e, t = errs[0], narrative(r)
        assert e["typed_value"] != e["true_value"]
        assert RC.get_path(r["form"]["fields"], e["field"]) == e["typed_value"]
        assert e["typed_value"] not in t, r["notification_id"]          # the narrative does not repeat the wrong value
        if e["field"].endswith(".name"):
            assert e["true_value"] in t                                  # ... and does state the right one


# 5. The perturbations are reproducible from the seed and match the error log
def test_form_fields_reproducible(pracs, notes):
    plan = RC.mismatch_plan(all_recs(notes))
    for r in all_recs(notes):
        fields, errors, kinds = RC.build_fields(r, pracs, plan.get(r["notification_id"]))
        stored = copy.deepcopy(r["form"]["fields"])
        stored["incident"]["what_happened"] = None
        assert stored == fields, r["notification_id"]
        assert r["form"]["planted_errors"] == errors and r["form"]["hard_case_types"] == kinds
        for e in errors:
            assert RC.get_path(r["form"]["fields"], e["field"]) == e["typed_value"], (r["notification_id"], e)


def test_planted_error_types(notes):
    types = {e["type"] for r in all_recs(notes) for e in r["form"]["planted_errors"]}
    assert {"dont_know", "clinic_in_name_field", "wrong_profession", "date_range", "field_narrative_mismatch"} <= types


# 6. Registration numbers in any rendering keep the 99 prefix (wrong ones too: digits swapped after it)
def test_registration_numbers_start_99(pracs, notes):
    real = set(pracs.registration_number)
    for r in all_recs(notes):
        kinds = set(r["hard_case_types"])
        found = REG.findall(narrative(r)) + [p["registration_number"] for p in r["form"]["fields"]["practitioner"]
                                             if REG.fullmatch(p["registration_number"] or "")]
        for reg in found:
            assert reg[3:5] == "99", (r["notification_id"], reg)
            assert reg in real or "wrong_registration_number" in kinds, (r["notification_id"], reg)


def test_no_fact_fields_never_contradict(notes):
    """Witnesses, consent and raised-elsewhere hold no facts, so they never give a definite answer
    the narrative could contradict (v0.1 drew "No" at random; fixed in form v0.2)."""
    for r in all_recs(notes):
        f = r["form"]["fields"]
        assert f["incident"]["were_there_witnesses"] in ("", "Not sure", "Yes"), r["notification_id"]
        assert f["incident"]["has_this_been_raised_elsewhere"]["raised_already"] in ("", "Not sure", "Yes")
        assert f["authorised_representative"]["do_you_have_their_consent"] in (None, "Yes")
