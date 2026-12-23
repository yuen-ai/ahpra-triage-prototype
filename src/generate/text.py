"""Step 4: write each notification's free text with Claude, from its truth record.

Adds `text` and `generation` {model, writer_requested, prompt_version, generation_date, style,
target_words, attempt} to every record in data/synthetic/notifications/*.jsonl. Half the records
in each set are written by each of config.WRITER_MODELS (see assign_writers).

Run: python -m src.generate.text [--only N-R001,N-H003] [--limit 3]
"""
from __future__ import annotations

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from . import config as C
from . import llm
from .notifications import read_jsonl, write_jsonl

SETS = ["representative", "hard_cases", "stress_test"]

SYSTEM = """You write synthetic notifications (complaints) about health practitioners in Australia, sent to Ahpra. They are test data for software that reads notifications; every person, place and number in them is fictional.

Write the notification as the notifier would, in the first person. Follow these rules exactly:
1. State every fact in FACTS. You may reword, reorder and spread them through the text, but each one must be clearly stated, with the same meaning and the same dates and numbers. "The notifier" in the facts is you.
2. Write each practitioner's name exactly as given in "name as written", character for character, every time you use it, including any spelling mistakes or nicknames. Do not correct it, expand it, or add a first name or title that is not there. Otherwise refer to them with the pronoun given.
3. If a workplace or registration number is given, include it exactly as written. If one is not given, do not mention one.
4. Add no new facts about the practitioner: no other names, numbers, workplaces, dates, incidents or behaviour beyond FACTS. You may add your own feelings, how it affected you, why you are writing and what you want to happen.
5. Do not name yourself or any other person. Write "Ahpra", not "AHPRA".
6. Keep to the requested length and style.
7. Output only the notification text: no title, preface or notes."""

PATIENT_STYLES = ["clear and tidy", "rambling and repetitive", "emotional and upset",
                  "out of order, jumping back and forth in time", "short and blunt",
                  "casual, with some spelling and grammar mistakes (but names, numbers and workplaces exactly as given)"]
OBSERVER_STYLES = ["formal workplace report", "concise factual report", "detailed report in short paragraphs",
                   "a bit hurried but factual"]
LENGTHS = [100, 180, 260, 380, 480]

ROLE_LINE = {
    "patient": "You are the patient.",
    "family member": "You are a family member of the person affected.",
    "other": "You are someone who knows and supports the person affected.",
    "colleague": "You are a colleague of the practitioner, writing a {type} notification.",
    "employer": "You are writing for the practitioner's employer (for example as a manager), making a {type} notification on behalf of the organisation.",
}


def style_for(rec: dict) -> tuple[str, int]:
    """Deterministic style and length from the seed and notification id."""
    h = int(hashlib.sha256(f"{C.SEED}:{rec['notification_id']}".encode()).hexdigest()[:8], 16)
    rng = np.random.default_rng(h)
    styles = OBSERVER_STYLES if rec["notifier_role"] in ("colleague", "employer") else PATIENT_STYLES
    return styles[int(rng.integers(len(styles)))], LENGTHS[int(rng.integers(len(LENGTHS)))]


def assign_writers(recs: list[dict]) -> dict[str, str]:
    """Split one set between the writer models: inside each sampling band, records are put in
    a fixed order from the seed and given to the writers in turn. The turn carries over from one
    band to the next, so the set as a whole is split as evenly as possible too."""
    order = lambda r: hashlib.sha256(f"{C.SEED}:writer:{r['notification_id']}".encode()).hexdigest()
    bands = {}
    for r in recs:
        bands.setdefault(str(r.get("sampling_band")), []).append(r)
    out, turn = {}, 0
    for band in sorted(bands):
        for r in sorted(bands[band], key=order):
            out[r["notification_id"]] = C.WRITER_MODELS[turn % len(C.WRITER_MODELS)]
            turn += 1
    return out


def user_prompt(rec: dict, pronouns: dict, feedback: str | None) -> str:
    style, words = style_for(rec)
    lines = [ROLE_LINE[rec["notifier_role"]].format(type=rec["notifier_type"]),
             f"You are writing on {rec['date_received']}.", "", "PRACTITIONERS:"]
    for p in rec["practitioners"]:
        lines.append(f"- name as written: {p['name_as_written']}")
        lines.append(f"  pronoun: {pronouns.get(p['practitioner_id'], 'they')}")
        lines.append(f"  profession (in your words): {p['profession'] or 'not given'}")
        lines.append(f"  workplace: {p['workplace'] or 'not given'}")
        lines.append(f"  registration number: {p['registration_number'] or 'not given'}")
    lines += ["", "FACTS:"] + [f"{i + 1}. {f}" for i, f in enumerate(rec["summary_facts"])]
    lines += ["", f"STYLE: {style}", f"LENGTH: about {words} words (never under {C.MIN_WORDS} or over {C.MAX_WORDS})"]
    if feedback:
        lines += ["", f"A previous draft had these problems; avoid them: {feedback}"]
    return "\n".join(lines)


def pronoun_map() -> dict:
    p = pd.read_csv(C.PRACTITIONERS_CSV, dtype=str, keep_default_na=False)
    return dict(zip(p.practitioner_id, p.sex.map({"M": "he", "F": "she"})))


def generate(rec: dict, pronouns: dict, attempt: int = 0, feedback: str | None = None,
             writer: str | None = None) -> dict:
    """Write (or rewrite) one record's text. A rewrite keeps the writer of the first draft."""
    style, words = style_for(rec)
    writer = writer or rec["legacy_generation"]["writer_requested"]
    out = llm.call(SYSTEM, user_prompt(rec, pronouns, feedback) + ("" if attempt == 0 else f"\n(attempt {attempt + 1})"),
                   model=writer)
    if out["stop_reason"] != "end_turn":
        raise RuntimeError(f"{rec['notification_id']}: stop_reason {out['stop_reason']}")
    rec["legacy_text"] = out["text"]
    rec["legacy_generation"] = {"model": out["model"], "writer_requested": writer, "prompt_version": C.TEXT_PROMPT_VERSION,
                         "generation_date": out["date"], "style": style, "target_words": words,
                         "attempt": attempt + 1}
    rec.pop("legacy_fact_check", None)
    return rec


def run(only=None, limit=None, workers=8):
    pronouns = pronoun_map()
    for name in SETS:
        path = C.NOTIFICATIONS_DIR / f"{name}.jsonl"
        recs = read_jsonl(path)
        writers = assign_writers(recs)
        todo = [r for r in recs if "legacy_text" not in r and (not only or r["notification_id"] in only)]
        if limit is not None:
            todo = todo[:limit]
        with ThreadPoolExecutor(workers) as ex:
            list(ex.map(lambda r: generate(r, pronouns, writer=writers[r["notification_id"]]), todo))
        write_jsonl(path, recs)
        print(f"text: {name}: {len(todo)} written, {sum('legacy_text' in r for r in recs)}/{len(recs)} have text")
    print("api:", json.dumps(llm.STATS))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated notification ids")
    ap.add_argument("--limit", type=int, help="at most this many per set")
    a = ap.parse_args()
    run(set(a.only.split(",")) if a.only else None, a.limit)


if __name__ == "__main__":
    main()
