"""Which forms a run covers: the 300 tuning forms, or the human-written held-out set (--held-out).
The held-out set is scored once per finished prompt version and never used for tuning."""
from __future__ import annotations

import json

from src.generate import config as C
from src.generate.notifications import read_jsonl

TUNING = ["representative", "hard_cases", "stress_test"]
HELD_OUT = ["heldout_human"]


def records(held_out: bool = False) -> list[dict]:
    if held_out:
        path = C.ROOT / "data" / "heldout_human" / "forms.jsonl"
        if not path.exists():
            raise SystemExit("The human-written held-out set is not published (see data/heldout_human/README.md)")
        return read_jsonl(path)
    return [r for s in TUNING for r in read_jsonl(C.NOTIFICATIONS_DIR / f"{s}.jsonl")]


def routes(held_out: bool = False) -> dict:
    """notification_id -> expected route. Held-out records carry their own."""
    if held_out:
        return {r["notification_id"]: r["expected_route"] for r in records(True)}
    return json.loads((C.ROOT / "evals" / "labels" / "expected_routes.json").read_text(encoding="utf-8"))
