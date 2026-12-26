"""The stories are not published. Without them, the tests that read them are skipped and say so."""
import pytest

from src.generate import config as C

NEED_STORIES = {"test_audit.py", "test_channels.py", "test_heldout_human.py", "test_synthetic_data.py"}
DO_NOT = {"test_a_reviewed_list_is_never_overwritten"}


def pytest_collection_modifyitems(items):
    if (C.NOTIFICATIONS_DIR / "representative.jsonl").exists():
        return
    for item in items:
        needs = {"notes", "recs", "rows", "sheet", "results"} & set(item.fixturenames) or item.name == "test_same_seed_same_data"
        if item.path.name in NEED_STORIES and item.name not in DO_NOT and needs:
            item.add_marker(pytest.mark.skip(reason="needs the stories, which are not published"))
