"""Step 5: check every notification text against its truth record; regenerate failures.

Two kinds of check:
  - code checks: names, workplaces and registration numbers appear exactly; no other
    registration-number-like strings; word count in range; "Ahpra" spelling
  - a Claude check that every summary_fact is stated, and that no new facts about the
    practitioner were added

A failing record is regenerated with feedback, up to MAX_REGENERATIONS times. The result
is stored in `fact_check` on each record. Records that still fail are reported.

Run: python -m src.generate.check
"""
from __future__ import annotations

import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor

from . import config as C
from . import llm
from . import text as T
from .notifications import read_jsonl, write_jsonl

REG_PATTERN = re.compile(r"\b[A-Z]{3}\d{10}\b")

SYSTEM = """You check synthetic test data. You get a notification text, the PRACTITIONER DETAILS the writer was given (name as written, profession, workplace, registration number), and a numbered list of FACTS that the text was meant to contain.

For each fact, decide whether the text clearly states it: the same meaning, the same dates, numbers and people, with no contradiction. Paraphrase is fine. A fact that is only hinted at, or stated with a different date or number, is not present.

Then list any new facts about the practitioner that the text adds beyond FACTS and PRACTITIONER DETAILS: other incidents, other behaviour, or other dates, places, people or numbers. These are not new facts: restating or rewording a fact or detail, anything that follows directly from one, and the notifier's feelings, the effect on them, and what they want done.

Answer in the JSON format requested."""

SCHEMA = {
    "type": "object",
    "properties": {
        "facts": {"type": "array", "items": {
            "type": "object",
            "properties": {"number": {"type": "integer"}, "present": {"type": "boolean"},
                           "evidence": {"type": "string"}},
            "required": ["number", "present", "evidence"], "additionalProperties": False}},
        "added_practitioner_facts": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["facts", "added_practitioner_facts"], "additionalProperties": False,
}


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def code_checks(rec: dict) -> list[str]:
    t = rec.get("legacy_text") or ""
    problems = []
    for p in rec["practitioners"]:
        if p["name_as_written"] not in t:
            problems.append(f'name "{p["name_as_written"]}" not written exactly')
        if p["workplace"] and p["workplace"] not in t:
            problems.append(f'workplace "{p["workplace"]}" not written exactly')
        if p["registration_number"] and p["registration_number"] not in t:
            problems.append(f'registration number {p["registration_number"]} missing')
    given = {p["registration_number"] for p in rec["practitioners"] if p["registration_number"]}
    for found in REG_PATTERN.findall(t):
        if found not in given:
            problems.append(f"registration number {found} was not in the truth record")
    words = len(t.split())
    if not C.MIN_WORDS <= words <= C.MAX_WORDS:
        problems.append(f"{words} words, outside {C.MIN_WORDS}-{C.MAX_WORDS}")
    if "AHPRA" in t:
        problems.append('wrote "AHPRA" instead of "Ahpra"')
    return problems


def claude_check(rec: dict) -> dict:
    facts = "\n".join(f"{i + 1}. {f}" for i, f in enumerate(rec["summary_facts"]))
    details = "\n".join(
        f"- {p['name_as_written']}; profession: {p['profession'] or 'not given'}; workplace: "
        f"{p['workplace'] or 'not given'}; registration number: {p['registration_number'] or 'not given'}"
        for p in rec["practitioners"])
    out = llm.call(SYSTEM, f"NOTIFICATION:\n{rec['legacy_text']}\n\nPRACTITIONER DETAILS:\n{details}\n\nFACTS:\n{facts}",
                   model=C.CHECK_MODEL, max_tokens=4000, schema=SCHEMA)
    return json.loads(out["text"])


def check_one(rec: dict, pronouns: dict) -> dict:
    history = list(rec.get("legacy_fact_check", {}).get("history", []))
    first = rec["legacy_generation"]["attempt"] - 1
    # A record last checked with an older check prompt gets a fresh set of retries
    last = first + C.MAX_REGENERATIONS if rec.get("legacy_fact_check", {}).get("prompt_version") not in (None, C.CHECK_PROMPT_VERSION) else C.MAX_REGENERATIONS
    for attempt in range(first, last + 1):
        problems = code_checks(rec)
        result = claude_check(rec)
        missing = [f["number"] for f in result["facts"] if not f["present"]]
        listed = {f["number"] for f in result["facts"]}
        missing += [i + 1 for i in range(len(rec["summary_facts"])) if i + 1 not in listed]
        if missing:
            problems.append("facts not clearly stated: " + "; ".join(rec["summary_facts"][i - 1] for i in sorted(set(missing))))
        if result["added_practitioner_facts"]:
            problems.append("added facts not in the list: " + "; ".join(result["added_practitioner_facts"]))
        rec["legacy_fact_check"] = {"prompt_version": C.CHECK_PROMPT_VERSION, "text_hash": text_hash(rec["legacy_text"]),
                             "passed": not problems, "problems": problems,
                             "facts_present": [f["present"] for f in sorted(result["facts"], key=lambda f: f["number"])],
                             "history": history + [{"attempt": rec["legacy_generation"]["attempt"], "problems": problems}]}
        history = rec["legacy_fact_check"]["history"]
        if not problems or attempt >= last:
            return rec
        feedback = " ".join(problems)
        if any("words, outside" in p for p in problems):
            feedback += f" Write no more than {C.RETRY_WORD_CAP} words."
        T.generate(rec, pronouns, attempt=attempt + 1, feedback=feedback)
    return rec


def run(workers=8):
    pronouns = T.pronoun_map()
    summary = {}
    for name in T.SETS:
        path = C.NOTIFICATIONS_DIR / f"{name}.jsonl"
        recs = read_jsonl(path)
        todo = [r for r in recs if "legacy_text" in r and not (
            r.get("legacy_fact_check", {}).get("passed") and r["legacy_fact_check"]["text_hash"] == text_hash(r["legacy_text"]))]
        with ThreadPoolExecutor(workers) as ex:
            list(ex.map(lambda r: check_one(r, pronouns), todo))
        write_jsonl(path, recs)
        failed = [r["notification_id"] for r in recs if "legacy_text" in r and not r.get("legacy_fact_check", {}).get("passed")]
        regen = sum(r.get("legacy_generation", {}).get("attempt", 1) > 1 for r in recs)
        no_text = sum("legacy_text" not in r for r in recs)
        summary[name] = {"records": len(recs), "checked": len(todo), "regenerated": regen, "failed": failed, "no_text": no_text}
        print(f"check: {name}: checked {len(todo)}, regenerated {regen}, still failing {len(failed)} {failed or ''}"
              + (f", {no_text} without text" if no_text else ""))
    print("api:", json.dumps(llm.STATS))
    return summary


def main():
    run()


if __name__ == "__main__":
    main()
