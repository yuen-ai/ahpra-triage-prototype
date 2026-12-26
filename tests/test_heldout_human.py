"""The human-written held-out set: the answer key does what each group says, and the sheet gives nothing away."""
import re
from collections import Counter

import pytest

from src.generate import config as C
from src.generate import heldout_human as K
from src.generate import notifications as N
from src.generate import plausible as P
from src.generate import scenarios as S
from src.generate.xlsx import read_xlsx


@pytest.fixture(scope="module")
def recs():
    return K.Kit().build()


@pytest.fixture(scope="module")
def sheet(recs, tmp_path_factory):
    path = tmp_path_factory.mktemp("kit") / "sheet.xlsx"
    K.write_sheet(recs, path)
    return read_xlsx(path, "Forms")


def test_groups_and_repeatable(recs):
    assert Counter(r["group"] for r in recs) == {"only_the_issue_stops_it": 15, "only_mandatory_stops_it": 3,
                                                 "should_be_fast_tracked": 10, "hard_case": 15, "messy_field": 7}
    assert [r["notification_id"] for r in recs] == [f"N-W{n:03d}" for n in range(1, 51)]
    if K.KEY.exists():
        assert N.read_jsonl(K.KEY) == recs


def test_each_group_is_stopped_only_by_what_it_tests(recs):
    want = {"only_the_issue_stops_it": ["high_risk_issue"], "only_mandatory_stops_it": ["mandatory"], "should_be_fast_tracked": []}
    for r in recs:
        if r["group"] in want:
            assert r["if_read_perfectly"]["reasons"] == want[r["group"]], r["notification_id"]
            assert r["expected_route"]["route"] == "auto"
    assert {t for r in recs if r["group"] == "hard_case" for t in r["hard_case_types"]} == set(C.HARD_CASE_TYPES)


def test_anything_that_should_reach_a_person_does(recs):
    for r in recs:
        if r["expected_route"]["route"] == "person" or r["high_risk_issue"]:
            assert r["if_read_perfectly"]["route"] == "person" or r["if_read_perfectly"]["flagged"], r["notification_id"]


def test_no_practitioner_from_the_tuning_sets_or_twice(recs):
    tuning = {p["practitioner_id"] for s in N.SET_SIZES for r in N.read_jsonl(C.NOTIFICATIONS_DIR / f"{s}.jsonl")
              for p in r["practitioners"]}
    ids = [p["practitioner_id"] for r in recs for p in r["practitioners"] if p["practitioner_id"]]
    assert len(ids) == len(set(ids)) and not set(ids) & tuning


def test_facts_are_complete(recs):
    for r in recs:
        facts = " ".join(r["summary_facts"])
        for d in r["incident_dates"]:
            assert N.fmt(N.date.fromisoformat(d)) in facts
        assert r["form"]["fields"]["incident"]["what_happened"] is None


def test_messy_forms(recs):
    messy = [r for r in recs if r["group"] == "messy_field"]
    for r in recs:
        assert len(r["form"]["planted_errors"]) == (r in messy) == bool(r["special_instruction"])
    for r in messy:
        e = r["form"]["planted_errors"][0]
        assert e["typed_value"] in r["special_instruction"] and e["typed_value"] != e["true_value"]
        if e["type"] in ("wrong_profession", "field_narrative_mismatch"):
            assert r["expected_route"]["route"] == "person"


def test_sheet_matches_key_and_shows_no_labels(recs, sheet):
    assert len(sheet) == 51 and all(len(row) == len(K.BRIEF) + len(K.BOXES) for row in sheet)
    labels = set(C.HARD_CASE_TYPES) | {r["group"] for r in recs} | {"high_risk", "P0"}
    for r, row in zip(recs, sheet[1:]):
        brief = "\n".join(row[:len(K.BRIEF)])
        assert row[0] == r["notification_id"] and not any(row[len(K.BRIEF):])
        assert not any(x in brief for x in labels)
        assert not re.search("notifier", brief, re.I)
        for m in r["practitioners"]:
            for v in (m["name_as_written"], m["workplace"], m["registration_number"]):
                assert not v or v in brief


def test_never_overwrites(tmp_path, monkeypatch):
    f = tmp_path / "s.xlsx"
    f.write_text("someone's work")
    monkeypatch.setattr(K, "SHEET", f)
    monkeypatch.setattr(K, "KEY", tmp_path / "none")
    monkeypatch.setattr(K.C, "ROOT", tmp_path)
    with pytest.raises(SystemExit):
        K.main()
    assert f.read_text() == "someone's work"


def test_every_template_has_a_rule():
    assert {s["facts"][0] for group in S.SCENARIOS.values() for s in group} == set(P.RULES)


def test_briefs_make_sense(recs):
    register = {r["practitioner_id"]: r for r in K.load_register()}
    for r in recs:
        nid, facts, main = r["notification_id"], " ".join(r["summary_facts"]), r["practitioners"][0]
        gaps = [(N.date.fromisoformat(r["date_received"]) - N.date.fromisoformat(d)).days for d in r["incident_dates"]]
        if r["notifier_role"] in ("colleague", "employer"):
            assert all(m["workplace"] for m in r["practitioners"]), f"{nid}: works there but does not know the workplace"
        if len(r["practitioners"]) > 1:
            assert len({m["workplace"] for m in r["practitioners"]}) == 1, nid
        if "three months" in facts:
            assert min(gaps) >= 90, nid
        if "three weeks" in facts:
            assert min(gaps) >= 21, nid
        if "last month" in facts:
            assert max(gaps) <= 31, nid
        if main["practitioner_id"]:
            p = register[main["practitioner_id"]]
            if "hospital visit" in facts:
                assert p["practice_name"].endswith("Hospital"), nid
            if r["notifier_role"] == "patient":
                assert P.place(p) != "aged care", nid
            if "prescribed" in facts:
                assert p["profession"] == P.DOCTOR and p["specialty"] not in ("Radiology", "Anaesthesia"), nid
