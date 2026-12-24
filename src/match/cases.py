"""Planted matching cases for situations the 300 forms never test (24 Dec 2026).

Structured inputs only (what the extraction step would hand over), built by seeded code from
the existing register: no narratives, no API calls, and no change to the 300 forms. The
expected route is set by how each case is built, not by running the matcher.

Output: evals/labels/match_cases.json. Run: python -m src.match.cases
"""
from __future__ import annotations

import json
import random
from collections import Counter, defaultdict

from src.extract.expected_routes import LAY_TO_PROFESSION
from src.generate import config as C

OUT = C.ROOT / "evals" / "labels" / "match_cases.json"
SEED, PER_TYPE = 20261224, 10


def build(register: list[dict]) -> list[dict]:
    rng = random.Random(SEED)
    full = Counter((r["first_name"], r["last_name"]) for r in register)
    at_work = defaultdict(list)
    for r in register:
        at_work[(r["last_name"], r["practice_name"])].append(r)
    first_at_work = Counter((r["first_name"], r["practice_name"]) for r in register)
    unique = [r for r in register if full[(r["first_name"], r["last_name"])] == 1 and " " not in r["last_name"]]
    alone = [r for r in unique if len(at_work[(r["last_name"], r["practice_name"])]) == 1
             and first_at_work[(r["first_name"], r["practice_name"])] == 1]
    states = sorted({r["state"] for r in register})
    professions = sorted({r["profession"] for r in register})
    cases = []

    def add(kind, r, route, state=None, **change):
        p = {"name": f"{r['first_name']} {r['last_name']}", "profession": r["profession"],
             "workplace": r["practice_name"], "registration_number": None, **change}
        cases.append({"case_id": f"M{len(cases) + 1:03d}", "type": kind, "state": state or r["state"],
                      "practitioner": p, "true_practitioner_id": r["practitioner_id"], "expected_route": route})

    def other_work(r):
        return rng.choice([x["practice_name"] for x in register
                           if x["state"] == r["state"] and x["practice_name"] != r["practice_name"]])

    def other(options, value):
        return rng.choice([o for o in options if o != value])

    for r in rng.sample(unique, PER_TYPE):
        add("workplace_differs", r, "person", workplace=other_work(r))
    for r in rng.sample(unique, PER_TYPE):
        add("state_differs", r, "person", state=other(states, r["state"]))
    for r in rng.sample(unique, PER_TYPE):
        add("state_differs_no_workplace", r, "person", state=other(states, r["state"]), workplace=None)
    for r in rng.sample(unique, PER_TYPE):
        add("number_right_workplace_differs", r, "person", workplace=other_work(r),
            registration_number=r["registration_number"])
    for r in rng.sample(unique, PER_TYPE):  # a mistyped number that happens to be someone else's
        add("number_belongs_to_someone_else", r, "person",
            registration_number=other([x["registration_number"] for x in register], r["registration_number"]))

    pairs = defaultdict(list)
    for r in register:
        if r["duplicate_name_group"]:
            pairs[r["duplicate_name_group"]].append(r)
    for _, (a, b) in sorted(pairs.items()):
        for r, twin in ((a, b), (b, a)):
            add("same_name_no_workplace", r, "person", workplace=None)
            add("same_name_all_details_right", r, "auto")
            if r["profession"] != twin["profession"]:
                # The dangerous one: the form gives the other person's profession.
                add("same_name_twins_profession", r, "person", workplace=None, profession=twin["profession"])
                add("same_name_twins_profession_with_workplace", r, "person", profession=twin["profession"])

    for r in rng.sample(alone, PER_TYPE):
        add("surname_only", r, "auto", name=r["last_name"])
    for r in rng.sample(alone, PER_TYPE):
        add("first_name_only", r, "auto", name=r["first_name"])
    for r in rng.sample(alone, PER_TYPE):
        add("surname_only_no_workplace", r, "person", name=r["last_name"], workplace=None)
    for r in rng.sample(alone, PER_TYPE):
        add("surname_only_profession_differs", r, "person", name=r["last_name"],
            profession=other(professions, r["profession"]))
    for group in [g for _, g in sorted(at_work.items()) if len(g) > 1][:PER_TYPE]:
        add("surname_shared_at_workplace", group[0], "person", name=group[0]["last_name"])
    for r in rng.sample(unique, PER_TYPE):
        add("full_name_no_workplace", r, "auto", workplace=None)

    for r in rng.sample(unique, PER_TYPE):  # Claude corrected the profession; the form's field is still wrong
        add("typed_profession_differs", r, "person",
            typed_profession=rng.choice([w for w, p in LAY_TO_PROFESSION.items() if p != r["profession"]]))
    names = Counter(n for r in register for n in {(r["first_name"], r["last_name"]), (r["preferred_name"], r["last_name"])})
    pref = [r for r in alone if r["preferred_name"] and names[(r["preferred_name"], r["last_name"])] == 1]
    for r in rng.sample(pref, PER_TYPE):
        add("preferred_name", r, "auto", name=f"{r['preferred_name']} {r['last_name']}")
    for r in rng.sample(pref, PER_TYPE):
        add("preferred_name_workplace_differs", r, "person", name=f"{r['preferred_name']} {r['last_name']}",
            workplace=other_work(r))
    return cases


def main():
    from src.match.match import load_register
    cases = build(load_register())
    OUT.write_text(json.dumps(cases, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(cases)} cases -> {OUT.relative_to(C.ROOT)}", dict(Counter(c["type"] for c in cases)))


if __name__ == "__main__":
    main()
