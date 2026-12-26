"""The audit list: every fast-tracked form is on it once, with everything Claude flagged. No API calls."""
import pytest

from src.extract.sets import records
from src.generate import config as C
from src.generate.notifications import read_jsonl
from src.generate.xlsx import read_xlsx, write_xlsx
from src.match.match import load_register
from src.score import audit as A
from src.score.evaluate import load_histories


@pytest.fixture(scope="module")
def results():
    return {r["notification_id"]: r for r in read_jsonl(C.EVAL_RESULTS_DIR / "2026-12-23-v3" / "extractions.jsonl")}


@pytest.fixture(scope="module")
def rows(results):
    return A.decisions(records(), results, load_register(), load_histories()[0])


def test_sheet_lists_every_fast_tracked_form_and_flag(rows, tmp_path):
    rows, flag = [dict(r) for r in rows], {"reason": "date_unclear", "detail": "Two dates, one visit."}
    last = [r for r in rows if r["route"] == "fast_track"][-1]
    last.update(flags=[flag], priority=A.FLAGGED)
    write_xlsx(tmp_path / "a.xlsx", A.sheets(rows, "x"))
    listed = read_xlsx(tmp_path / "a.xlsx", "Fast-tracked")[1:]
    fast = {r["notification_id"] for r in rows if r["route"] == "fast_track"}
    assert fast and sorted(r[1] for r in listed) == sorted(fast)
    assert [r[0] for r in listed] == sorted(r[0] for r in listed)
    assert listed[0][1] == last["notification_id"] and flag["detail"] in listed[0][7]  # flagged ones come first
    assert len(read_xlsx(tmp_path / "a.xlsx", "All forms")) == len(rows) + 1


def test_nothing_high_risk_is_on_the_list(rows):
    for r in rows:
        if r["route"] == "fast_track":
            assert not set(r["issues"]) & C.HIGH_RISK_ISSUES and all(p["score"] <= A.MAX_SCORE for p in r["practitioners"])


def test_a_reviewed_list_is_never_overwritten(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "EVAL_RESULTS_DIR", tmp_path)
    (tmp_path / "r").mkdir()
    (tmp_path / "r" / "audit.xlsx").write_text("notes")
    with pytest.raises(SystemExit):
        A.run("r", "x")
