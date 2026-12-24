"""Design doc step 7: link each extracted practitioner to the register. Plain code, no API calls.

Rules (decided 24 Dec 2026, docs/design.md):
  - Any detail that DIFFERS from the register (name, workplace, state, profession) goes to a
    person to confirm. Typos and unlisted short names count as different; first name or preferred
    name as listed on the register, with the surname, counts as the same.
  - More than one possible practitioner always goes to a person.
  - A detail that is MISSING (surname only, first name only, blank workplace) is not flagged on
    its own, provided the other details point to exactly one person.
  - Profession never rules anyone in or out; a different profession is only flagged. The profession typed on the form is checked as well as the extracted one, so a
    wrong profession that Claude corrected is still flagged.

Outcome per practitioner:
  matched   one person, nothing differs: the only outcome that needs no human
  confirm   one person proposed, but something differs or too little is known
  choose    more than one possible person
  no_match  nobody on the register fits
"""
from __future__ import annotations

import csv
import re
import unicodedata

from rapidfuzz import fuzz

from src.extract.expected_routes import LAY_TO_PROFESSION
from src.generate import config as C

MATCH_VERSION = "match-v2"
NEAR = 85  # rapidfuzz ratio (0-100) at or above which two different strings count as a likely typo
TITLES = {"dr", "prof", "professor", "mr", "mrs", "ms", "miss", "mx", "nurse", "sister"}


def norm(s: str | None) -> str:
    s = unicodedata.normalize("NFC", s or "").casefold()
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", "", s)).strip()


def plain(s: str) -> str:
    """Without accents, for the similarity check only: a missing accent is a near match, not the same."""
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))


def near(a: str, b: str) -> bool:
    return fuzz.ratio(plain(a), plain(b)) >= NEAR


def norm_name(s: str | None) -> str:
    words = norm(s).split()
    while len(words) > 1 and words[0] in TITLES:
        words.pop(0)
    return " ".join(words)


def load_register(path=C.PRACTITIONERS_CSV) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["_first"], r["_last"], r["_pref"] = norm(r["first_name"]), norm(r["last_name"]), norm(r["preferred_name"])
        r["_work"] = norm(r["practice_name"])
    return rows


def name_level(name: str, r: dict) -> str | None:
    """exact (legal or listed preferred name) | near (typo) | partial (one name only) | partial_near | None."""
    first, last, pref = r["_first"], r["_last"], r["_pref"]
    if name == f"{first} {last}" or (pref and name == f"{pref} {last}"):
        return "exact"
    if name in (last, first) or (pref and name == pref):
        return "partial"
    if " " in name:
        return "near" if near(name, f"{first} {last}") or (pref and near(name, f"{pref} {last}")) else None
    return "partial_near" if near(name, last) or near(name, first) else None


def compare(p: dict, state: str | None, r: dict, level: str | None) -> dict:
    """Each detail against one register row: same | missing | different."""
    def cmp(given, same):
        return "missing" if not given else "same" if same else "different"
    prof = p.get("profession") if p.get("profession") != "Not stated" else None
    # Vague or unregistered words typed on the form ("therapist", "counsellor") contradict nothing.
    typed = LAY_TO_PROFESSION.get((p.get("typed_profession") or "").strip().casefold())
    given = [x for x in (prof, typed) if x]
    return {
        "name": "missing" if not norm_name(p.get("name")) else
                {"exact": "same", "partial": "missing"}.get(level, "different"),
        "workplace": cmp(norm(p.get("workplace")), norm(p.get("workplace")) == r["_work"]),
        "state": cmp(state, state == r["state"]),
        "profession": cmp(given, all(x == r["profession"] for x in given)),
    }


def result(outcome: str, reasons: list[str], rows: list[dict], comparison: dict | None = None) -> dict:
    return {"outcome": outcome, "route": "auto" if outcome == "matched" else "person", "reasons": reasons,
            "practitioner_id": rows[0]["practitioner_id"] if outcome == "matched" else None,
            "candidates": [r["practitioner_id"] for r in rows], "comparison": comparison}


def possible_people(name: str, workplace: str, register: list[dict]) -> list[tuple[dict, str]]:
    """Everyone the name could mean, narrowed by workplace but never by profession or state."""
    named = [(r, lv) for r in register if (lv := name_level(name, r))]
    exact = [x for x in named if x[1] == "exact"]
    if workplace:
        # A likely typo of a workplace counts only if nobody fits the workplace as written:
        # "Allenville Private Hospital" and "Susanville Private Hospital" are near, but different.
        here = ([x for x in named if x[0]["_work"] == workplace]
                or [x for x in named if near(workplace, x[0]["_work"])])
        if here:
            # Someone elsewhere with exactly this name is still possible if nobody here has it.
            return here if not exact or any(lv == "exact" for _, lv in here) else here + exact
    full = exact or [x for x in named if x[1] == "near"]
    # One name only and no workplace that fits: too weak to propose anyone unless no workplace was given.
    return full or ([] if workplace else [x for x in named if x[1] == "partial"])


def match_one(p: dict, state: str | None, register: list[dict]) -> dict:
    """p: name, profession, workplace, registration_number as extracted from the form, and
    typed_profession: the profession field exactly as the notifier typed it."""
    name, workplace = norm_name(p.get("name")), norm(p.get("workplace"))
    number = re.sub(r"\s", "", p.get("registration_number") or "").upper()
    people = possible_people(name, workplace, register) if name else []
    if number:
        hit = [r for r in register if r["registration_number"] == number]
        if not hit:
            return result("confirm" if len(people) == 1 else "choose" if people else "no_match",
                          ["unmatched_registration"], [r for r, _ in people])
        people = [(hit[0], name_level(name, hit[0]) if name else None)]
    if not people:
        return result("no_match", ["no_register_match"], [])
    if len(people) > 1:
        return result("choose", ["more_than_one_person"], [r for r, _ in people])
    r, level = people[0]
    comp = compare(p, state, r, level)
    reasons = [f"{k}_differs" for k, v in comp.items() if v == "different"]
    # A number alone, or one name with no workplace, is too little to be sure.
    if comp["name"] == "missing" and (not name or (not number and comp["workplace"] == "missing")):
        reasons.append("too_little_detail")
    return result("confirm" if reasons else "matched", reasons, [r], comp)


def match_form(practitioners: list[dict], fields: dict, register: list[dict]) -> dict:
    """All practitioners on one form. The form is automatic only if every one is matched.

    fields: the form's own fields, for the state and each profession as typed. If the number of
    practitioners extracted differs from the number on the form, a person checks it."""
    state, typed = fields["before_you_begin"]["incident_state"], [x["profession"] for x in fields["practitioner"]]
    paired = len(typed) == len(practitioners)
    res = [match_one({**p, "typed_profession": typed[k] if paired else None}, state, register)
           for k, p in enumerate(practitioners)]
    auto = paired and res and all(x["route"] == "auto" for x in res)
    return {"route": "auto" if auto else "person", "practitioner_count_differs": not paired, "practitioners": res}
