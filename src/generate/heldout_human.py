"""Human-written held-out set: 50 answer keys and the sheet people fill in. No API calls.

  data/heldout_human/spare_version_2/answer_key.jsonl    truth records in the same format as the other sets, with the
                                         form built except for the boxes the writer types
  data/heldout_human/spare_version_2/fill_in_sheet.xlsx  one row per form for the writers; no labels in it

The set is held out: never use it to tune the prompt or the rules, and score it once per finished
prompt version. It is kept outside data/synthetic/notifications so the tuning code never reads it.

It uses the same register, issue categories and fact templates as the 300 tuning forms, with new
practitioners, dates and combinations. So it tests people's wording, not new kinds of complaint.

Groups (known only to the answer key):
  only_the_issue_stops_it  15  high-risk issue, voluntary; everything else passes the fast-track rule
  only_mandatory_stops_it   3  mandatory, issue not high risk; everything else passes
  should_be_fast_tracked   10  every check passes
  hard_case                15  one of each hard-case recipe (notifications.HARD_CASES)
  messy_field               7  one planted error in a box the writer types

Run: python -m src.generate.heldout_human
It refuses to run if either file exists, so a sheet with people's work in it is never overwritten.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from datetime import date, timedelta

import numpy as np
import pandas as pd

from src.extract.expected_routes import LAY_TO_PROFESSION, reasons_for
from src.match.match import load_register, match_form
from src.score.evaluate import load_histories
from src.score.fast_track import MAX_SCORE, decide
from src.score.prone_hp import score

from . import config as C
from . import history as H
from . import notifications as N
from . import plausible as P
from . import render_channels as R
from . import scenarios as S
from . import text as T
from .xlsx import write_xlsx

SEED = C.SEED + 500
SET_NAME = "heldout_human"
OUT_DIR = C.ROOT / "data" / SET_NAME / "spare_version_2"  # version 1 is the one that was filled in; it is not published
KEY, SHEET = OUT_DIR / "answer_key.jsonl", OUT_DIR / "fill_in_sheet.xlsx"
MED, DENT = "Medical practitioner", "Dental practitioner"
OTHER = "other"

# (issue, profession): doctors and dentists are included on purpose, because the 300 tuning forms
# hardly test them. A doctor with a high-risk issue and a score of 24 or less is uncommon.
ONLY_ISSUE = [("Sexual boundaries", MED), ("Mental health", MED), ("Use or supply of medications", MED),
              ("Physical health", MED), ("Sexual boundaries", DENT), ("Honesty", DENT),
              ("Sexual boundaries", OTHER), ("Substance use", OTHER), ("Substance use", OTHER),
              ("Mental health", OTHER), ("Mental health", OTHER), ("Physical health", OTHER),
              ("Honesty", OTHER), ("Honesty", OTHER), ("Use or supply of medications", OTHER)]
ONLY_MANDATORY = [("Treatment, communication and other clinical issues", OTHER), ("Procedures", MED),
                  ("Prescribing or dispensing", MED)]
FAST = [("Treatment, communication and other clinical issues", MED), ("Interpersonal behaviour", MED),
        ("Records and reports", DENT), ("Fees and servicing", DENT),
        ("Treatment, communication and other clinical issues", OTHER), ("Records and reports", OTHER),
        ("Fees and servicing", OTHER), ("Interpersonal behaviour", OTHER), ("Other conduct issues", OTHER),
        ("Compliance with conditions", OTHER)]
MESSY = ["mismatch_date", "mismatch_date", "mismatch_name", "wrong_profession", "wrong_profession",
         "clinic_in_name_field", "date_range"]
WORDS = [60, 100, 150, 220]  # suggested lengths; people may write what they like


class HeldOutBuilder(N.Builder):
    """The tuning-set builder, able to fix the issue so each group holds what it should."""
    forced_issue = None

    def __init__(self, *args):
        super().__init__(*args)
        self.told = Counter()  # how often each issue and each template has been used

    def pick_issue(self, *args, **kw):
        """The fixed issue, or the least-used of a few weighted draws, so writers don't get the same story again."""
        return self.forced_issue or min([super(HeldOutBuilder, self).pick_issue(*args, **kw) for _ in range(8)],
                                        key=lambda i: self.told[i])

    # Set by record() before anything else is drawn
    current = None  # the practitioner the record is about
    using: list = []  # first fact of each template used in it

    def record(self, set_name, notifier_type, pr, role, **kw):
        self.current, self.using = pr, []
        return super().record(set_name, notifier_type, pr=pr, role=role, **kw)

    def scenarios_for(self, *args):
        """Only stories that make sense for this practitioner, and of those the least used."""
        found = [s for s in super().scenarios_for(*args) if P.RULES[s["facts"][0]]["who"](self.current)]
        least = min((self.told[s["facts"][0]] for s in found), default=0)
        return [s for s in found if self.told[s["facts"][0]] == least]

    def scenario_facts(self, issue, group, role, name, pt, svc):
        svc = P.service(self.current)
        out = super().scenario_facts(issue, group, role, name, pt, svc)
        self.using = self.using + [next(s["facts"][0] for s in S.SCENARIOS[issue] if s["facts"][0].format(
            P=name, pt=pt, Pt=pt[0].upper() + pt[1:], svc=svc).lower() == out[0].lower())]
        return out

    def affected(self, role):
        return self.choice(P.affected(role, self.current))

    def mention(self, pr, role, notifier_type, name=None, workplace=True, reg="auto"):
        """Colleagues and employers always know where the practitioner works."""
        return super().mention(pr, role, notifier_type, name, True if role in ("colleague", "employer") else workplace, reg)

    def sensible(self, rec) -> bool:
        if not P.timing_ok(self.using, [date.fromisoformat(d) for d in rec["incident_dates"]], date.fromisoformat(rec["date_received"])):
            return False
        if len(rec["practitioners"]) > 1:  # they were there together, so both workplaces are known or neither
            return (len({m["workplace"] for m in rec["practitioners"]}) == 1 and P.RULES[self.using[0]]["witnessed"])
        return True

    def accept(self, rec):
        self.told.update(self.using + rec["issue_categories"][:1])

    def finish(self, set_name, *args, **kw):
        rec = super().finish("representative", *args, **kw)
        rec["set"] = set_name
        return rec


class Kit:
    def __init__(self):
        self.pracs = pd.read_csv(C.PRACTITIONERS_CSV, dtype=str, keep_default_na=False)
        full, held, base = H.build_history(self.pracs)
        self.b = HeldOutBuilder(self.pracs, full, held, base, SEED)
        self.rng = np.random.default_rng(SEED + 1)
        self.register = load_register()
        self.rows = {r["practitioner_id"]: r for r in self.register}
        self.held, _ = load_histories()
        self.by_id = self.pracs.set_index("practitioner_id")
        self.regs = set(self.pracs.registration_number)
        # Nobody from the tuning sets appears again, apart from the few same-name pairs (see hard_case).
        self.b.used = {p["practitioner_id"] for s in N.SET_SIZES for r in N.read_jsonl(C.NOTIFICATIONS_DIR / f"{s}.jsonl")
                       for p in r["practitioners"] if p["practitioner_id"]}

    # ---- what the pipeline would do if Claude read the form perfectly ----------
    def perfect(self, rec: dict) -> dict:
        ps = [{"name": m["name_as_written"], "workplace": m["workplace"], "registration_number": m["registration_number"],
               "profession": self.rows[m["practitioner_id"]]["profession"] if m["practitioner_id"] else "Psychologist"}
              for m in rec["practitioners"]]
        match = match_form(ps, rec["form"]["fields"], self.register)
        on, issue = date.fromisoformat(rec["date_received"]), rec["issue_categories"][0]
        scores = {x["practitioner_id"]: score(self.rows[x["practitioner_id"]], self.held.get(x["practitioner_id"], []),
                                              on, issue)["score"] for x in match["practitioners"] if x["route"] == "auto"}
        flagged = any(x["reason"] == "field_narrative_conflict" for x in rec["expected_route"]["reasons"])
        extraction = {"primary_issue": {"category": issue},
                      "other_issues": [{"category": c} for c in rec["issue_categories"][1:]],
                      "notifier_type": rec["notifier_type"],
                      "review_reasons": [x for x in rec["expected_route"]["reasons"] if x["reason"] == "field_narrative_conflict"]}
        reasons = decide(extraction, match["route"] == "auto", [(self.rows[i], s) for i, s in scores.items()])
        return {"route": "person" if reasons else "fast_track", "reasons": reasons, "scores": scores, "flagged": flagged}

    # ---- the form, minus what the writer types ---------------------------------
    def add_form(self, rec: dict, messy: str | None) -> None:
        """build_fields fills the boxes writers never see. Its random typing errors are replaced:
        here the writer makes the only planted one, by following an instruction."""
        fields, _, _ = R.build_fields(rec, self.pracs, None)
        main = rec["practitioners"][0]
        days = [date.fromisoformat(d) for d in rec["incident_dates"]]
        true_dates = " and ".join(N.fmt(d) for d in days)
        boxes = [{"name": m["name_as_written"], "profession": m["profession"] or "", "workplace": m["workplace"] or "",
                  "registration_number": m["registration_number"] or ""} for m in rec["practitioners"]]
        typed_dates, errors, kinds, instruction = true_dates, [], [], ""

        def log(field, kind, typed, true):
            errors.append({"field": field, "type": kind, "typed_value": typed, "true_value": true})

        if messy == "mismatch_date":
            shift = int(self.rng.choice([-10, -7, 7, 10]))
            if days[-1] + timedelta(days=shift) > date.fromisoformat(rec["date_received"]):
                shift = -shift  # not after the form is submitted
            typed_dates = " and ".join(N.fmt(d + timedelta(days=shift)) for d in days)
            log("incident.dates", "field_narrative_mismatch", typed_dates, true_dates)
            instruction = f'In the DATE box type "{typed_dates}" (wrong on purpose). In your story, use the real date: {true_dates}.'
        elif messy == "mismatch_name":
            wrong = R.misspell(main["name_as_written"], self.rng)
            log("practitioner[0].name", "field_narrative_mismatch", wrong, main["name_as_written"])
            boxes[0]["name"] = wrong
            instruction = (f'In the NAME box type "{wrong}" (wrong on purpose). '
                           f'In your story, write the real name: {main["name_as_written"]}.')
        elif messy == "wrong_profession":
            wrong = R.pick(self.rng, self.contradictions(main))
            log("practitioner[0].profession", "wrong_profession", wrong, main["profession"])
            boxes[0]["profession"] = wrong
            instruction = (f'In the PROFESSION box type "{wrong}" (wrong on purpose). '
                           f'In your story, call them by their real profession: {main["profession"]}.')
        elif messy == "clinic_in_name_field":
            log("practitioner[0].name", "clinic_in_name_field", main["workplace"], main["name_as_written"])
            boxes[0]["name"] = main["workplace"]
            instruction = (f'In the NAME box type the workplace, "{main["workplace"]}", as if you misread the form. '
                           f'In your story, use the real name: {main["name_as_written"]}.')
        elif messy == "date_range":
            typed_dates = f"{days[0]:%B %Y}"
            log("incident.dates", "date_range", typed_dates, true_dates)
            instruction = f'In the DATE box type only "{typed_dates}". In your story, give the full date.'
        if messy and messy.startswith("mismatch"):
            kinds.append("field_narrative_mismatch")
        fields["practitioner"] = boxes
        fields["incident"].update(dates=typed_dates, what_happened=None)
        if "position" in fields["about_you"]:  # drawn at random; it can contradict what the writer says
            fields["about_you"]["position"] = ""
        rec["channel"] = "online_form"
        rec["form"] = {"form_model_version": C.FORM_MODEL_VERSION, "fields": fields, "planted_errors": errors,
                       "hard_case_types": kinds}
        rec["special_instruction"] = instruction

    def contradictions(self, m: dict) -> list[str]:
        """Words for a different registered profession ("surgeon" does not contradict "doctor")."""
        true = self.rows[m["practitioner_id"]]["profession"]
        return [w for w in R.WRONG_PROFESSION[S.group_of(true)] if LAY_TO_PROFESSION.get(w, true) != true]

    def complete(self, rec: dict, group: str, messy: str | None = None) -> dict:
        self.add_form(rec, messy)
        reasons = reasons_for(rec, self.pracs, self.by_id, self.regs)
        rec["expected_route"] = {"route": "person" if reasons else "auto", "reasons": reasons}
        rec["group"], rec["if_read_perfectly"] = group, self.perfect(rec)
        return rec

    # ---- groups ----------------------------------------------------------------
    def low_scoring(self, issue: str, profession: str, notifier_type: str, wanted: set[str], group: str) -> dict:
        """A form that passes every fast-track check except `wanted`."""
        ok = [r["state"] not in C.PARTIAL_COVERAGE_STATES
              and (r["profession"] == profession if profession != OTHER else r["profession"] not in (MED, DENT))
              and score(r, self.held.get(r["practitioner_id"], []), C.REFERENCE_DATE, issue)["score"] <= MAX_SCORE
              for r in self.register]
        self.b.forced_issue = issue
        try:
            return self.draw(notifier_type, group, lambda: self.b.pick_practitioner(np.array(ok), uniform=True),
                             check=lambda r: set(r["if_read_perfectly"]["reasons"]) == wanted and r["expected_route"]["route"] == "auto")
        finally:
            self.b.forced_issue = None

    def draw(self, notifier_type, group, pick, role=None, hard=(), messy=None, check=lambda r: True) -> dict:
        """Draw records until one makes sense and passes `check`. Rejected practitioners go back in the pool."""
        for _ in range(1500):
            before = set(self.b.used)
            pr = pick()
            who = role or self.b.role_for(notifier_type)
            self.b.current = pr
            if P.affected(who, pr) and any(self.b.scenarios_for(i, S.group_of(pr.profession), who) for i in
                                           ([self.b.forced_issue] if self.b.forced_issue else ["Interpersonal behaviour"])):
                rec = self.b.record(SET_NAME, notifier_type, pr=pr, role=who, hard=hard)
                if self.b.sensible(rec) and self.can_be_messy(rec, messy):
                    self.complete(rec, group, messy)
                    if check(rec):
                        self.b.accept(rec)
                        return rec
            self.b.used = before
        raise SystemExit(f"nothing suitable: {group}, {self.b.forced_issue}, {hard}, {messy}")

    def can_be_messy(self, rec, kind) -> bool:
        main = rec["practitioners"][0]
        return not (kind == "clinic_in_name_field" and not main["workplace"]
                    or kind == "wrong_profession" and not self.contradictions(main))

    def hard_case(self, kinds: list[str]) -> dict:
        if kinds == ["practitioner_not_registered"]:
            return self.complete(self.b.not_registered(SET_NAME), "hard_case")
        # Someone who does not know the workplace (same name, no number) has to be a patient, not a colleague.
        role = "employer" if "notifier_is_employer" in kinds else "colleague" if "wrong_registration_number" in kinds else "patient"
        kind = "mandatory" if role == "employer" and "missing_registration_number" in kinds else "voluntary"
        return self.draw(kind, "hard_case", lambda: self.b.practitioner_for(kinds), role=role, hard=kinds)

    def messy(self, kind: str) -> dict:
        return self.draw("voluntary", "messy_field", self.b.pick_practitioner, messy=kind)

    def build(self) -> list[dict]:
        recs = [self.low_scoring(i, p, "voluntary", {"high_risk_issue"}, "only_the_issue_stops_it") for i, p in ONLY_ISSUE]
        recs += [self.low_scoring(i, p, "mandatory", {"mandatory"}, "only_mandatory_stops_it") for i, p in ONLY_MANDATORY]
        recs += [self.low_scoring(i, p, "voluntary", set(), "should_be_fast_tracked") for i, p in FAST]
        recs += [self.hard_case(k) for k in N.HARD_CASES]
        recs += [self.messy(k) for k in MESSY]
        self.rng.shuffle(recs)  # so that the order tells the writer nothing
        for n, r in enumerate(recs, 1):
            r["notification_id"] = f"N-W{n:03d}"
            r["suggested_words"] = R.pick(self.rng, WORDS)
        return recs


# ---- the sheet ---------------------------------------------------------------
def to_you(fact: str) -> str:
    """A fact from the truth record, addressed to the writer."""
    for a, b in [(r"\bthe notifier says they made\b", "you made"), (r"\bthe notifier's\b", "your"),
                 (r"\ba friend the notifier cares for\b", "your friend"), (r"\ba resident the notifier visits\b", "the resident"),
                 (r"\ba client the notifier supports\b", "your client"),
                 (r"\bthe notifier was\b", "you were"),
                 (r"\bthe notifier\b", "you"), (r"\bwhen they asked for a copy\b", "when you asked for a copy"),
                 (r"\byou had said they were allergic\b", "you had said you were allergic"),
                 (r"^(You went to an emergency .*) and was found", r"\1 and were found"), (r"\ba appointment\b", "an appointment"),
                 (r"\btold you to stop seeing their GP\b", "told you to stop seeing your GP")]:
        fact = re.sub(a, b, fact, flags=re.I)
    return fact[0].upper() + fact[1:]


YOU_ARE = {"patient": "You are the patient.", "colleague": "You are a colleague of the practitioner, and a registered health practitioner.",
           "employer": "You are a manager writing for the practitioner's employer."}


def you_are(rec: dict) -> str:
    facts = " ".join(rec["summary_facts"])
    role = rec["notifier_role"]
    if role == "family member":
        m = re.search(r"notifier's (\w+)", facts)
        line = f"You are writing about what happened to your {m.group(1)}." if m else "You are writing for a member of your family."
    elif role == "other":
        who = next((w for k, w in [("a friend", "a friend you care for"), ("a resident", "a care home resident you visit"),
                                   ("a client", "a client you support")] if f"{k} the notifier" in facts.lower()),
                   "someone you support")
        line = f"You are writing about what happened to {who}."
    else:
        line = YOU_ARE[role]
    if rec["notifier_type"] == "mandatory":
        line += " This is a mandatory notification: the law requires you to report it."
    return line


def practitioner_brief(rec: dict, pronouns: dict) -> str:
    out = []
    for k, m in enumerate(rec["practitioners"], 1):
        lines = [f"PRACTITIONER {k}"] if len(rec["practitioners"]) > 1 else []
        lines += [f"Name: {m['name_as_written']}", f"Profession: {m['profession']}",
                  f"Workplace: {m['workplace'] or '(leave this out)'}",
                  f"Registration number: {m['registration_number'] or '(leave this out)'}",
                  f"Pronoun: {pronouns.get(m['practitioner_id'], 'they')}"]
        out.append("\n".join(lines))
    return "\n\n".join(out)


BRIEF = [("Form", 9), ("Who you are", 26), ("What you know about the practitioner", 36), ("What happened", 48),
         ("Date you fill in the form", 14), ("Special instruction", 34), ("Suggested length", 11)]
BOXES = [("Writer (A, B, C...)", 9), ("Practitioner 1: name", 22), ("Practitioner 1: profession", 18),
         ("Practitioner 1: workplace", 24), ("Practitioner 1: registration number", 19),
         ("Practitioner 2: name", 22), ("Practitioner 2: profession", 18), ("Practitioner 2: workplace", 24),
         ("Practitioner 2: registration number", 19), ("When did it happen?", 20), ("What happened? (your own words)", 80),
         ("Anything unclear? (not part of the form)", 26)]
GUIDE = [
    ("h", "How to fill in this sheet"),
    ("p", "This is for a learning project that tests whether software can read complaints about health practitioners. It needs "
          "complaints written by people. Everything here is made up. It is not connected to Ahpra, and nothing is sent to Ahpra."),
    ("h", "What to do"),
    ("p", "1. Go to the Forms tab. Each row is one form. Take any rows you like; it is fine to do only a few."),
    ("p", "2. Read the grey columns. They tell you who you are pretending to be and what happened."),
    ("p", "3. Fill in the yellow columns, as if you were typing into an online complaint form."),
    ("h", "The short boxes"),
    ("p", "Copy names, workplaces and registration numbers exactly as they are in the grey column, even if one looks misspelled."),
    ("p", "Where the grey column says (leave this out), you forgot it or do not have it. Leave the box blank or write something like \"not sure\", and do not mention it in your story."),
    ("p", "Write dates any way you normally would."),
    ("p", "Fill in the Practitioner 2 boxes only when the grey column lists two practitioners."),
    ("p", "If there is a special instruction, follow it exactly. Some boxes are meant to be wrong."),
    ("h", "Your story"),
    ("p", "Use your own words. Please do not copy the sentences from the grey column. Write as you really would: rambling, blunt, "
          "upset, with typos or without. Do not tidy it up."),
    ("p", "Include every point under What happened, with the same dates, amounts and numbers. The order is up to you."),
    ("p", "Use the practitioner's name at least once, spelled as it is in the grey column. Do not put a registration number in the story."),
    ("p", "You can add how you felt, how it affected you and what you want to happen. Do not add anything else the practitioner did, "
          "or any new names, places or dates."),
    ("p", "The suggested length is only a guide. Anything from 40 to 400 words is fine."),
    ("h", "Please do not"),
    ("p", "Do not use AI, including to fix or reword your text. The whole point is that a person wrote it."),
    ("p", "Do not use anything from real life: no real people, clinics or complaints."),
    ("p", "Do not put your own name anywhere. Use a letter (A, B, C...) in the Writer column."),
    ("h", "Before you start"),
    ("p", "Some forms mention sexual misconduct, self-harm, or drug and alcohol use. Skip any row you would rather not write."),
    ("p", "What you write may be published in a public code repository, without your name."),
]


def write_sheet(recs: list[dict], path) -> None:
    pronouns = T.pronoun_map()
    rows = []
    for r in recs:
        facts = "\n".join(f"- {to_you(f)}" for f in r["summary_facts"])
        brief = [r["notification_id"], you_are(r), practitioner_brief(r, pronouns), facts, N.fmt(date.fromisoformat(r["date_received"])),
                 r["special_instruction"], f"about {r['suggested_words']} words"]
        rows.append([(v, "brief") for v in brief] + [("", "box")] * len(BOXES))
    write_xlsx(path, [
        {"name": "Read me first", "widths": [110], "rows": [[(t, "heading" if k == "h" else "text")] for k, t in GUIDE]},
        {"name": "Forms", "widths": [w for _, w in BRIEF + BOXES], "freeze": (1, 1),
         "rows": [[(h, "brief_head") for h, _ in BRIEF] + [(h, "box_head") for h, _ in BOXES]] + rows}])


def main():
    for p in (KEY, SHEET):
        if p.exists():
            raise SystemExit(f"{p.relative_to(C.ROOT)} already exists and may hold people's work. Move it away first.")
    recs = Kit().build()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    N.write_jsonl(KEY, recs)
    write_sheet(recs, SHEET)
    print(f"{len(recs)} forms -> {KEY.relative_to(C.ROOT)}, {SHEET.relative_to(C.ROOT)}")


if __name__ == "__main__":
    main()
