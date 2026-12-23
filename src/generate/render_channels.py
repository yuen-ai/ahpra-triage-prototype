"""Step 6: render every truth record as an online "Raise a concern" form submission.

The truth record is not changed. Each record gets:
  channel  "online_form"
  form     {form_model_version, fields (one key per form step), planted_errors,
            hard_case_types, generation, fact_check}

The form fields are built in code from the truth record with a per-record seed, so they
are reproducible and every deliberate inconsistency is logged in `planted_errors`. Only
`fields.incident.what_happened` (the notifier's own words) is written by Claude, by the
same writer model as the record's legacy text, and checked by config.CHECK_MODEL.

The field list approximates Ahpra's published form steps and information requirements; it
has not been checked against the live form (form_model_version "v0.1-approx"). Nothing here
contacts the Ahpra portal.

Run: python -m src.generate.render_channels [--only N-R001,N-H003] [--no-api]
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
from faker import Faker

from . import config as C
from . import llm
from . import scenarios as S
from . import text as T
from .check import REG_PATTERN, text_hash
from .notifications import read_jsonl, write_jsonl

SETS = T.SETS
FORM_SECTIONS = ["before_you_begin", "privacy", "about_you", "authorised_representative",
                 "practitioner", "incident", "documents", "review"]
NAME_KINDS = {"typo_in_name", "nickname_only", "first_name_and_clinic_only", "same_name_ambiguity",
              "practitioner_not_registered", "multiple_practitioners"}
REG_KINDS = {"missing_registration_number", "wrong_registration_number"}
DONT_KNOW = ["don't know", "not sure", "unknown", "?"]
WRONG_PROFESSION = {S.DOC: ["nurse", "specialist", "surgeon"], S.NUR: ["doctor", "midwife", "carer"],
                    S.MID: ["nurse", "doctor"], S.DEN: ["dental nurse", "orthodontist"],
                    S.PSY: ["counsellor", "psychiatrist"], S.PHA: ["chemist shop owner", "doctor"],
                    S.ALLIED: ["physio", "chiropractor", "therapist"]}
ROLE_OPTION = {"patient": "I am the patient", "family member": "I am a family member or carer of the patient",
               "other": "Other (friend, support person or advocate)",
               "colleague": "I am a registered health practitioner", "employer": "I am an employer"}
EMPLOYER_POSITIONS = ["Practice manager", "Director of nursing", "Clinical director", "Operations manager",
                      "Nurse unit manager", "Practice owner"]
DOCS_PATIENT = ["IMG_{n}.jpg", "screenshot_{n}.png", "supporting_document.pdf", "letter.docx", "scan_{n}.pdf"]
DOCS_OBSERVER = ["incident_report.pdf", "file_note_{n}.docx", "statement.pdf", "attachment_{n}.pdf"]

FORM_SYSTEM = """You write synthetic test data: what a person types into the "What happened?" box of Ahpra's online form for raising a concern about a health practitioner in Australia. Every person, place and number is fictional.

The person has already filled in the form's other boxes (their own details, the practitioner's details, dates). Now they type their account in this one free-text box, in the first person. People often repeat details from the other boxes, and they write as they would in a web form: no letter heading, sometimes no greeting or sign-off.

Follow these rules exactly:
1. State every fact in FACTS. You may reword, reorder and spread them through the text, but each one must be clearly stated, with the same meaning and the same dates and numbers. "The notifier" in the facts is you.
2. Write each practitioner's name exactly as given in "name as written", character for character, every time you use it, including any spelling mistakes or nicknames. Do not correct it, expand it, or add a first name or title that is not there. Otherwise refer to them with the pronoun given.
3. If a workplace is given, include it exactly as written. If one is not given, do not mention one. Do not write any registration number.
4. Add no new facts about the practitioner: no other names, numbers, workplaces, dates, incidents or behaviour beyond FACTS. You may add your own feelings, how it affected you, why you are writing and what you want to happen.
5. Do not name yourself or any other person. Write "Ahpra", not "AHPRA".
6. Keep to the requested length and style.
7. Output only the text typed into the box."""

CHECK_SYSTEM = """You check synthetic test data: an online complaint form. You get the FORM FIELDS the notifier filled in, the WHAT HAPPENED text they typed, and a numbered list of FACTS the submission was meant to contain. Some form fields are blank, vague or wrong on purpose; that is not a problem for you to report.

For each fact, decide whether the WHAT HAPPENED text or the form fields clearly state it: the same meaning, the same dates, numbers and people, with no contradiction. Paraphrase is fine. A fact that is only hinted at, or stated with a different date or number, is not present.

Then list any new facts about the practitioner that the WHAT HAPPENED text adds beyond FACTS and FORM FIELDS: other incidents, other behaviour, or other dates, places, people or numbers. These are not new facts: restating or rewording a fact or field, anything that follows directly from one, and the notifier's feelings, the effect on them, and what they want done.

Answer in the JSON format requested."""

FORM_LENGTHS = [80, 140, 220, 320]


# ---- seeds and small helpers -------------------------------------------------
def rng_for(nid: str, purpose: str) -> np.random.Generator:
    h = int(hashlib.sha256(f"{C.SEED}:{purpose}:{nid}".encode()).hexdigest()[:8], 16)
    return np.random.default_rng(h)


def pick(rng, seq):
    return seq[int(rng.integers(len(seq)))]


def no_conflict(value: str, replacement: str) -> str:
    """Fields the narrative writer never sees (witnesses, consent, raised elsewhere) must not
    assert something the narrative may contradict. v0.1 drew "No" or "not able to consent"
    at random, which clashed with some narratives (found by the extraction baseline). The
    same random draw is kept, so every other field stays as it was; only a definite answer
    the truth record does not support is replaced."""
    return replacement if value in ("No", "They are not able to consent") else value


def fmt_date(d: date, style: int) -> str:
    return [f"{d:%d/%m/%Y}", f"{d.day} {d:%B %Y}", f"{d.day}/{d.month}/{d:%y}", f"{d:%B} {d.day}"][style]


def misspell(name: str, rng) -> str:
    """A plausible re-spelling of one word of a name, used for field/narrative mismatches."""
    parts = name.split(" ")
    i = max(range(len(parts)), key=lambda k: len(parts[k]))  # the longest word, usually the surname
    w = parts[i]
    for _ in range(50):
        j = int(rng.integers(1, len(w) - 1))
        cand = w[:j] + w[j + 1] + w[j] + w[j + 2:] if rng.random() < 0.5 else w[:j] + w[j] + w[j:]
        if cand != w:
            parts[i] = cand
            return " ".join(parts)
    raise ValueError(name)


def mismatch_plan(all_recs: list[dict]) -> dict[str, str]:
    """Pick the records that get a field_narrative_mismatch and its kind ('name' or 'date').
    config.FORM_MISMATCHES are spread over the representative and hard-case sets."""
    rng = np.random.default_rng(C.SEED + 60)
    out = {}
    for set_name, n in C.FORM_MISMATCHES.items():
        ids = [r["notification_id"] for r in all_recs if r["set"] == set_name
               and r["practitioners"][0]["practitioner_id"] is not None]
        chosen = sorted(rng.choice(ids, size=n, replace=False).tolist())
        for k, nid in enumerate(chosen):
            rec = next(r for r in all_recs if r["notification_id"] == nid)
            name_ok = not (set(rec["hard_case_types"]) & NAME_KINDS)
            out[nid] = "name" if (k % 2 == 0 and name_ok) else "date"
    return out


# ---- build the structured fields ---------------------------------------------
def build_fields(rec: dict, pracs: pd.DataFrame, mismatch: str | None):
    """Returns (fields, planted_errors, form_hard_case_types). Deterministic per record."""
    nid = rec["notification_id"]
    rng = rng_for(nid, "form")
    fake = Faker("en_AU")
    fake.seed_instance(int(rng.integers(2**31)))
    by_id = pracs.set_index("practitioner_id")
    role, kinds = rec["notifier_role"], set(rec["hard_case_types"])
    errors, form_kinds = [], []
    main = rec["practitioners"][0]
    pr = by_id.loc[main["practitioner_id"]] if main["practitioner_id"] else None

    def log(field, kind, typed, true):
        errors.append({"field": field, "type": kind, "typed_value": typed, "true_value": true})

    # Step 1: before you begin
    if pr is not None:
        state = pr.state
    else:
        st = [s for s, _ in C.STATES]
        state = str(rng.choice(st, p=np.array([w for _, w in C.STATES]) / sum(w for _, w in C.STATES)))
    before = {"incident_state": state, "consent_to_continue": "Yes"}

    # Step 2: privacy
    can_be_anon = role in ("patient", "family member", "other")
    anonymous = can_be_anon and rng.random() < C.FORM_ANONYMOUS_SHARE
    privacy = {"anonymous": "Yes" if anonymous else "No",
               "may_share_my_identity_with_practitioner": None if anonymous else pick(rng, ["Yes", "No", "Not sure"])}

    # Step 3: about you
    if anonymous:
        about = {"first_name": "", "last_name": "", "email": ""}
    else:
        first, last = fake.first_name(), fake.last_name()
        email = re.sub(r"[^a-z.]", "", f"{first}.{last}".lower()) + "@example.com"
        about = {"first_name": first, "last_name": last, "email": email}
    about["your_role"] = ROLE_OPTION[role]
    if role == "employer":
        about["position"] = pick(rng, EMPLOYER_POSITIONS)
        about["organisation"] = main["workplace"] or ""
    about["are_you_a_registered_health_practitioner"] = "Yes" if role == "colleague" else "No"
    about["is_this_a_mandatory_notification"] = (
        ("Yes" if rec["notifier_type"] == "mandatory" else "No") if role in ("colleague", "employer") else None)

    # Step 4: authorised representative
    acting = role in ("family member", "other")
    rep = {"making_this_on_behalf_of_someone_else": "Yes" if acting else "No",
           "do_you_have_their_consent": no_conflict(pick(rng, ["Yes", "Yes", "No", "They are not able to consent"]), "Yes")
           if acting else None}

    # Step 5 (practitioner details; part of "about the concern")
    practitioners = []
    for k, m in enumerate(rec["practitioners"]):
        p = {"name": m["name_as_written"], "profession": m["profession"] or "",
             "workplace": m["workplace"] or "", "registration_number": m["registration_number"] or ""}
        path = f"practitioner[{k}]"
        if not m["registration_number"]:
            if rng.random() < 0.35:
                p["registration_number"] = pick(rng, DONT_KNOW)
                log(f"{path}.registration_number", "dont_know", p["registration_number"], None)
        if not m["workplace"] and rng.random() < 0.3:
            p["workplace"] = pick(rng, DONT_KNOW)
            log(f"{path}.workplace", "dont_know", p["workplace"], None)
        touchable = k == 0 and not (kinds & (NAME_KINDS | REG_KINDS)) and mismatch != "name" and pr is not None
        if touchable and m["workplace"] and rng.random() < C.FORM_CLINIC_IN_NAME_SHARE:
            log(f"{path}.name", "clinic_in_name_field", m["workplace"], m["name_as_written"])
            p["name"] = m["workplace"]
        elif touchable and m["profession"] and rng.random() < C.FORM_WRONG_PROFESSION_SHARE:
            wrong = pick(rng, [w for w in WRONG_PROFESSION[S.group_of(pr.profession)] if w != m["profession"]])
            log(f"{path}.profession", "wrong_profession", wrong, m["profession"])
            p["profession"] = wrong
        elif touchable and m["workplace"] and rng.random() < 0.05:
            log(f"{path}.workplace", "blank", "", m["workplace"])
            p["workplace"] = ""
        practitioners.append(p)

    # Step 5 (incident)
    incidents = [date.fromisoformat(d) for d in rec["incident_dates"]]
    style = int(rng.integers(4))
    true_dates = " and ".join(fmt_date(d, style) for d in incidents)
    typed_dates = true_dates
    if mismatch == "date":
        shift = int(rng.choice([-10, -7, -3, 3, 7, 10]))
        typed_dates = " and ".join(fmt_date(d + timedelta(days=shift), style) for d in incidents)
        log("incident.dates", "field_narrative_mismatch", typed_dates, true_dates)
        form_kinds.append("field_narrative_mismatch")
    elif rng.random() < C.FORM_DATE_RANGE_SHARE:
        a, b = incidents[0] - timedelta(days=int(rng.integers(5, 25))), incidents[-1] + timedelta(days=int(rng.integers(5, 25)))
        typed_dates = f"{a:%B} {a.year}" if (a.month, a.year) == (b.month, b.year) else f"between {a:%B} and {b:%B %Y}"
        log("incident.dates", "date_range", typed_dates, true_dates)
    elif rng.random() < 0.04:
        typed_dates = ""
        log("incident.dates", "blank", "", true_dates)
    if mismatch == "name":
        wrong = misspell(main["name_as_written"], rng)
        log("practitioner[0].name", "field_narrative_mismatch", wrong, main["name_as_written"])
        practitioners[0]["name"] = wrong
        form_kinds.append("field_narrative_mismatch")

    if "multiple_practitioners" in kinds:
        witnesses = "Yes"
    else:
        witnesses = no_conflict(pick(rng, ["No", "No", "Not sure", ""]), "")
    if rec["related_complaint_id"]:
        raised = {"raised_already": "Yes", "details": "I made an earlier complaint to Ahpra"}
    else:
        raised = {"raised_already": no_conflict(pick(rng, ["No", "No", "No", "Not sure"]), ""), "details": ""}
    incident = {"dates": typed_dates, "where": main["workplace"] or "", "what_happened": None,
                "were_there_witnesses": witnesses, "has_this_been_raised_elsewhere": raised}

    # Step 6: documents (file names only)
    n_docs = int(rng.choice([0, 0, 1, 1, 2, 3]))
    pool = DOCS_OBSERVER if role in ("colleague", "employer") else DOCS_PATIENT
    docs = sorted({pick(rng, pool).format(n=int(rng.integers(1000, 9999))) for _ in range(n_docs)})

    # Step 7: review and submit
    received = date.fromisoformat(rec["date_received"])
    submitted = datetime(received.year, received.month, received.day) + timedelta(minutes=int(rng.integers(6 * 60, 23 * 60)))
    fields = {"before_you_begin": before, "privacy": privacy, "about_you": about,
              "authorised_representative": rep, "practitioner": practitioners, "incident": incident,
              "documents": docs, "review": {"submitted_at": submitted.isoformat(timespec="minutes"),
                                            "declaration_accepted": "Yes"}}
    return fields, errors, form_kinds


# Fields that state no fact from the truth record. A change to them alone keeps the narrative
# and its fact check (the narrative writer never sees any form field).
NO_FACT_PATHS = ["incident.what_happened", "incident.were_there_witnesses",
                 "incident.has_this_been_raised_elsewhere.raised_already",
                 "authorised_representative.do_you_have_their_consent"]


def strip(fields: dict, paths: list[str]) -> dict:
    f = copy.deepcopy(fields)
    for p in paths:
        *head, last = p.split(".")
        cur = f
        for h in head:
            cur = cur[h]
        cur[last] = None
    return f


def get_path(fields: dict, path: str):
    """Value at a planted-error path such as 'practitioner[0].name' or 'incident.dates'."""
    cur = fields
    for part in path.split("."):
        m = re.fullmatch(r"(\w+)\[(\d+)\]", part)
        cur = cur[m.group(1)][int(m.group(2))] if m else cur[part]
    return cur


# ---- Claude: write and check "what happened" ---------------------------------
def style_for(rec: dict) -> tuple[str, int]:
    rng = rng_for(rec["notification_id"], "form-style")
    styles = T.OBSERVER_STYLES if rec["notifier_role"] in ("colleague", "employer") else T.PATIENT_STYLES
    return pick(rng, styles), pick(rng, FORM_LENGTHS)


def user_prompt(rec: dict, pronouns: dict, feedback: str | None) -> str:
    style, words = style_for(rec)
    lines = [T.ROLE_LINE[rec["notifier_role"]].format(type=rec["notifier_type"]),
             f"You are filling in the form on {rec['date_received']}.", "", "PRACTITIONERS:"]
    for p in rec["practitioners"]:
        lines.append(f"- name as written: {p['name_as_written']}")
        lines.append(f"  pronoun: {pronouns.get(p['practitioner_id'], 'they')}")
        lines.append(f"  profession (in your words): {p['profession'] or 'not given'}")
        lines.append(f"  workplace: {p['workplace'] or 'not given'}")
    lines += ["", "FACTS:"] + [f"{i + 1}. {f}" for i, f in enumerate(rec["summary_facts"])]
    lines += ["", f"STYLE: {style}",
              f"LENGTH: about {words} words (never under {C.FORM_MIN_WORDS} or over {C.FORM_MAX_WORDS})"]
    if feedback:
        lines += ["", f"A previous draft had these problems; avoid them: {feedback}"]
    return "\n".join(lines)


def write_narrative(rec: dict, pronouns: dict, attempt: int = 0, feedback: str | None = None) -> None:
    form = rec["form"]
    writer = rec["legacy_generation"]["writer_requested"]
    style, words = style_for(rec)
    out = llm.call(FORM_SYSTEM, user_prompt(rec, pronouns, feedback) + ("" if attempt == 0 else f"\n(attempt {attempt + 1})"),
                   model=writer)
    if out["stop_reason"] != "end_turn":
        raise RuntimeError(f"{rec['notification_id']}: stop_reason {out['stop_reason']}")
    form["fields"]["incident"]["what_happened"] = out["text"]
    form["generation"] = {"model": out["model"], "writer_requested": writer, "prompt_version": C.FORM_TEXT_PROMPT_VERSION,
                          "generation_date": out["date"], "style": style, "target_words": words, "attempt": attempt + 1}
    form.pop("fact_check", None)


def fields_as_text(fields: dict) -> str:
    """The form as a reader sees it, without the free-text box and the document list."""
    f = copy.deepcopy(fields)
    f["incident"].pop("what_happened")
    f.pop("documents")
    return json.dumps(f, indent=1, ensure_ascii=False)


def code_checks(rec: dict) -> list[str]:
    form = rec["form"]
    t = form["fields"]["incident"]["what_happened"] or ""
    problems = []
    for k, m in enumerate(rec["practitioners"]):
        if m["name_as_written"] not in t:
            problems.append(f'name "{m["name_as_written"]}" not written exactly')
        if m["workplace"] and m["workplace"] not in t and form["fields"]["practitioner"][k]["workplace"] != m["workplace"]:
            problems.append(f'workplace "{m["workplace"]}" not written exactly')
    for found in REG_PATTERN.findall(t):
        problems.append(f"registration number {found} written in the text")
    for e in form["planted_errors"]:
        if e["type"] == "field_narrative_mismatch" and e["typed_value"] and e["typed_value"] in t:
            problems.append(f'the text repeats the wrong form value "{e["typed_value"]}"')
    words = len(t.split())
    if not C.FORM_MIN_WORDS <= words <= C.FORM_MAX_WORDS:
        problems.append(f"{words} words, outside {C.FORM_MIN_WORDS}-{C.FORM_MAX_WORDS}")
    if "AHPRA" in t:
        problems.append('wrote "AHPRA" instead of "Ahpra"')
    return problems


def claude_check(rec: dict) -> dict:
    from .check import SCHEMA
    facts = "\n".join(f"{i + 1}. {f}" for i, f in enumerate(rec["summary_facts"]))
    t = rec["form"]["fields"]["incident"]["what_happened"]
    out = llm.call(CHECK_SYSTEM, f"FORM FIELDS:\n{fields_as_text(rec['form']['fields'])}\n\nWHAT HAPPENED:\n{t}\n\nFACTS:\n{facts}",
                   model=C.CHECK_MODEL, max_tokens=4000, schema=SCHEMA)
    return json.loads(out["text"])


def check_one(rec: dict, pronouns: dict) -> dict:
    form = rec["form"]
    history = list(form.get("fact_check", {}).get("history", []))
    for attempt in range(form["generation"]["attempt"] - 1, C.MAX_REGENERATIONS + 1):
        problems = code_checks(rec)
        result = claude_check(rec)
        listed = {f["number"] for f in result["facts"]}
        missing = sorted({f["number"] for f in result["facts"] if not f["present"]}
                         | {i + 1 for i in range(len(rec["summary_facts"])) if i + 1 not in listed})
        if missing:
            problems.append("facts not clearly stated: " + "; ".join(rec["summary_facts"][i - 1] for i in missing))
        if result["added_practitioner_facts"]:
            problems.append("added facts not in the list: " + "; ".join(result["added_practitioner_facts"]))
        t = form["fields"]["incident"]["what_happened"]
        history = history + [{"attempt": form["generation"]["attempt"], "problems": problems}]
        form["fact_check"] = {"prompt_version": C.FORM_CHECK_PROMPT_VERSION, "text_hash": text_hash(t),
                              "passed": not problems, "problems": problems,
                              "facts_present": [f["present"] for f in sorted(result["facts"], key=lambda f: f["number"])],
                              "history": history}
        if not problems or attempt >= C.MAX_REGENERATIONS:
            return rec
        feedback = " ".join(problems)
        if any("words, outside" in p for p in problems):
            feedback += f" Write no more than {C.FORM_RETRY_WORD_CAP} words."
        write_narrative(rec, pronouns, attempt=attempt + 1, feedback=feedback)
    return rec


# ---- run -------------------------------------------------------------------
def build_forms(recs_by_set: dict[str, list[dict]], pracs: pd.DataFrame) -> None:
    """Add or refresh the structured form fields (no API). Keeps an existing narrative,
    generation and check when the fields have not changed."""
    plan = mismatch_plan([r for s in SETS for r in recs_by_set[s]])
    for s in SETS:
        for r in recs_by_set[s]:
            fields, errors, kinds = build_fields(r, pracs, plan.get(r["notification_id"]))
            old = r.get("form")
            if old:
                kept_text = old["fields"]["incident"]["what_happened"]
                if strip(old["fields"], NO_FACT_PATHS) == strip(fields, NO_FACT_PATHS) and old["planted_errors"] == errors:
                    fields["incident"]["what_happened"] = kept_text
                    form = {**old, "form_model_version": C.FORM_MODEL_VERSION, "fields": fields}
                    changed = [p for p in NO_FACT_PATHS if get_path(old["fields"], p) != get_path(fields, p)]
                    if changed and form.get("fact_check"):  # these fields hold no facts, so the check stands
                        form["fact_check"] = {**form["fact_check"], "fields_changed_after_check":
                                              sorted(set(form["fact_check"].get("fields_changed_after_check", [])) | set(changed))}
                    r["channel"], r["form"] = "online_form", form
                    continue
            r["channel"] = "online_form"
            r["form"] = {"form_model_version": C.FORM_MODEL_VERSION, "fields": fields,
                         "planted_errors": errors, "hard_case_types": kinds}


def run(only=None, no_api=False, workers=8):
    pracs = pd.read_csv(C.PRACTITIONERS_CSV, dtype=str, keep_default_na=False)
    pronouns = T.pronoun_map()
    recs_by_set = {s: read_jsonl(C.NOTIFICATIONS_DIR / f"{s}.jsonl") for s in SETS}
    build_forms(recs_by_set, pracs)
    summary = {}
    for s in SETS:
        recs = recs_by_set[s]
        if not no_api:
            todo = [r for r in recs if not r["form"]["fields"]["incident"]["what_happened"]
                    and (not only or r["notification_id"] in only)]
            with ThreadPoolExecutor(workers) as ex:
                list(ex.map(lambda r: write_narrative(r, pronouns), todo))
            tocheck = [r for r in recs if r["form"]["fields"]["incident"]["what_happened"] and not (
                r["form"].get("fact_check", {}).get("passed")
                and r["form"]["fact_check"]["text_hash"] == text_hash(r["form"]["fields"]["incident"]["what_happened"]))]
            with ThreadPoolExecutor(workers) as ex:
                list(ex.map(lambda r: check_one(r, pronouns), tocheck))
        write_jsonl(C.NOTIFICATIONS_DIR / f"{s}.jsonl", recs)
        written = [r for r in recs if r["form"]["fields"]["incident"]["what_happened"]]
        failed = [r["notification_id"] for r in written if not r["form"].get("fact_check", {}).get("passed")]
        summary[s] = {"records": len(recs), "with_narrative": len(written),
                      "regenerated": sum(r["form"].get("generation", {}).get("attempt", 1) > 1 for r in written),
                      "failed": failed,
                      "field_narrative_mismatch": sum("field_narrative_mismatch" in r["form"]["hard_case_types"] for r in recs),
                      "planted_errors": sum(len(r["form"]["planted_errors"]) for r in recs)}
        print(f"forms: {s}: {json.dumps(summary[s])}")
    print("api:", json.dumps(llm.STATS), "estimated cost", llm.estimated_cost())
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated notification ids to write (all forms are still built)")
    ap.add_argument("--no-api", action="store_true", help="build form fields only")
    a = ap.parse_args()
    run(set(a.only.split(",")) if a.only else None, a.no_api)


if __name__ == "__main__":
    main()
