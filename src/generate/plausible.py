"""Which stories make sense for which practitioner, place and dates (human-written set only).

The tuning-set generator combines templates, people, workplaces and dates freely, which gives
some briefs no person could write sensibly. Every template in scenarios.SCENARIOS needs a rule
here, keyed by its first fact; a template without one raises KeyError.
"""
from __future__ import annotations

from datetime import date

from . import scenarios as S

DOCTOR, NURSE, MIDWIFE, DENTIST = "Medical practitioner", "Nurse", "Midwife", "Dental practitioner"
PSYCH, PHARM, PHYSIO, OT = "Psychologist", "Pharmacist", "Physiotherapist", "Occupational therapist"
BODY = {PHYSIO, "Osteopath", "Chiropractor", "Podiatrist", "Chinese medicine practitioner"}
OWN_CLIENTS = BODY | {OT, PSYCH, DENTIST}  # they book, bill and write reports themselves


def place(r: dict) -> str:
    """hospital | aged care | clinic (everywhere else)"""
    w = r["practice_name"]
    return "aged care" if w.endswith("Aged Care") else "hospital" if w.endswith("Hospital") else "clinic"


def is_(r, *professions):
    return r["profession"] in professions


def doctor(r, *not_these):
    return r["profession"] == DOCTOR and r["specialty"] not in ("Non-clinical", *not_these)


def prescriber(r):
    return doctor(r, "Radiology", "Anaesthesia")


def rule(who, repeat=False, min_days=0, max_days=None, two_dates=False, witnessed=False):
    """who: does it fit this register row. repeat: can happen on two dates. two_dates: must.
    min_days / max_days: from each incident to the day of the form. witnessed: a second
    practitioner could have been there and not stopped it."""
    return dict(who=who, repeat=repeat or two_dates, min_days=min_days, max_days=max_days, two_dates=two_dates, witnessed=witnessed)


def anyone(r):
    return r["specialty"] != "Non-clinical"


RULES = {
    # Physical and mental health, substance use
    "{P} looked very unwell and had to sit down twice during {pt}'s {svc}.": rule(anyone),
    "{P} has had two falls at work in the last month.": rule(anyone, two_dates=True, max_days=30),
    "{P} started crying during {pt}'s {svc} and said they could not cope any more.": rule(anyone),
    "{P} told a colleague they were having thoughts of harming themselves.": rule(anyone),
    "The notifier smelled alcohol on {P}'s breath during {pt}'s {svc}.": rule(anyone),
    "Staff found {P} asleep in a storeroom during a shift.": rule(lambda r: anyone(r) and place(r) == "hospital"),
    "{P} arrived at work smelling strongly of alcohol.": rule(lambda r: r["profession"] in OWN_CLIENTS),
    # Records and reports
    "{P}'s notes say {pt} was examined, but no examination took place.": rule(
        lambda r: doctor(r, "Radiology", "Psychiatry") or is_(r, DENTIST) or r["profession"] in BODY),
    "{P} promised to send a report to {pt}'s insurer but never sent it.": rule(
        lambda r: doctor(r, "Radiology", "Anaesthesia", "Emergency and ICU") or r["profession"] in BODY | {OT, PSYCH}, min_days=100),
    "{P} wrote up notes for a session that did not happen.": rule(lambda r: r["profession"] in BODY | {OT, PSYCH}),
    # Medications
    "{P} gave {pt} a packet of sleeping tablets without a prescription.": rule(
        lambda r: prescriber(r) or is_(r, NURSE, PHARM), repeat=True, witnessed=True),
    "{P} was seen putting leftover patient medication into their own bag.": rule(
        lambda r: doctor(r, "Radiology") or is_(r, NURSE, MIDWIFE, PHARM), repeat=True, witnessed=True),
    # Honesty
    "{P} told {pt} they were a specialist, but they are not.": rule(
        lambda r: (doctor(r) and r["specialty"] in ("General practice", "Non-specialist")) or r["profession"] in BODY | {DENTIST, PSYCH}),
    "{P} billed for appointments with clients who had not attended.": rule(lambda r: False),  # 14 in a month, but one date
    # Fees
    "{Pt} was charged $480 for a {svc} that was quoted at $150.": rule(
        lambda r: r["profession"] in OWN_CLIENTS or (doctor(r) and place(r) == "clinic")),
    "{P} cancelled {pt}'s {svc} three times without notice.": rule(lambda r: False),  # three times, but one or two dates
    # Interpersonal behaviour
    "{P} shouted at {pt} in front of other people in the waiting room.": rule(
        lambda r: anyone(r) and place(r) != "aged care" and not is_(r, PHARM), repeat=True, witnessed=True),
    "{P} made a rude comment about {pt}'s accent.": rule(anyone, repeat=True, witnessed=True),
    "{P} swore at a junior colleague in front of patients.": rule(anyone, repeat=True, witnessed=True),
    # Sexual boundaries
    "{P} sent {pt} personal text messages asking to meet for a drink.": rule(
        lambda r: anyone(r) and not is_(r, PHARM) and place(r) != "aged care", repeat=True),
    "{P} made comments about {pt}'s body that had nothing to do with the treatment.": rule(anyone, repeat=True, witnessed=True),
    "A patient told staff that {P} touched her inappropriately during an examination.": rule(anyone),
    # Compliance with conditions
    "{P} saw {pt} alone even though a sign in the clinic said a chaperone must be present.": rule(
        lambda r: anyone(r) and place(r) == "clinic", repeat=True),
    "{P} has conditions on their registration that stop them working night shifts.": rule(lambda r: False),  # four shifts "last month"
    # Other conduct
    "{P} talked about {pt}'s diagnosis with someone else in the waiting room.": rule(
        lambda r: anyone(r) and place(r) != "aged care" and not is_(r, PHARM)),
    "{P} advertised on social media that their treatment cures anxiety.": rule(
        lambda r: (doctor(r, "Radiology", "Anaesthesia", "General practice", "Non-specialist") and place(r) == "clinic") or r["profession"] in BODY | {PSYCH}),
    # Prescribing or dispensing
    "{P} prescribed {pt} an antibiotic that {pt} had said they were allergic to.": rule(lambda r: prescriber(r) and r["specialty"] != "Psychiatry"),
    "{P} gave {pt} the wrong strength of blood pressure tablets.": rule(lambda r: is_(r, PHARM)),
    "{P} prescribed ten times the usual dose of a blood thinner.": rule(lambda r: prescriber(r) and r["specialty"] != "Psychiatry"),
    # Procedures
    "{P} removed the wrong tooth during {pt}'s {svc}.": rule(
        lambda r: r["subtype"] == "Dentist or dental prosthetist"),
    "{Pt} was left with a large bruise and numbness after a procedure by {P}.": rule(
        lambda r: doctor(r, "Psychiatry") or is_(r, NURSE) or r["profession"] in BODY),
    "{P} started a procedure without checking the patient's identity.": rule(
        lambda r: r["specialty"] in ("Surgery", "Obstetrics and gynaecology", "Anaesthesia"), witnessed=True),
    # Treatment and communication
    "{P} did not examine {pt}'s leg before saying it was nothing serious.": rule(
        lambda r: doctor(r, "Radiology", "Psychiatry", "Anaesthesia", "Obstetrics and gynaecology") or is_(r, NURSE, PHYSIO, "Podiatrist", "Osteopath"),
        witnessed=True),
    "{P} did not explain the results of {pt}'s tests.": rule(lambda r: doctor(r, "Anaesthesia") or is_(r, NURSE, MIDWIFE, "Optometrist")),
    "{P} spent most of {pt}'s {svc} talking about their own problems.": rule(lambda r: is_(r, PSYCH), repeat=True),
    "{P} did not act on a patient's abnormal test result for three weeks.": rule(
        lambda r: doctor(r, "Anaesthesia") or is_(r, NURSE, MIDWIFE), min_days=30),
}


def service(r: dict) -> str:
    group = S.group_of(r["profession"])
    if group in (S.DEN, S.PSY, S.PHA):
        return S.SERVICE[group]
    return {"hospital": "hospital visit", "aged care": "stay", "clinic": "appointment"}[place(r)]


def affected(role: str, r: dict) -> list[str] | None:
    """Who the story can be about, or None if this notifier would not be writing about this practitioner."""
    old = ["mother", "father", "husband", "wife", "grandmother"]
    women = ["wife", "partner", "daughter", "sister"]
    if role in ("colleague", "employer"):
        return ["a patient"]
    aged, midwife = place(r) == "aged care", r["profession"] == MIDWIFE
    if role == "patient":
        return None if aged else ["the notifier"]
    if role == "family member":
        return [f"the notifier's {x}" for x in (old if aged else women if midwife else S.RELATIVES)]
    friend, resident, client = S.OTHER_CONTACTS
    return [resident] if aged else [friend, client] if midwife else [friend, resident, client]


def timing_ok(first_facts: list[str], incidents: list[date], received: date) -> bool:
    days = [(received - d).days for d in incidents]
    for f in first_facts:
        x = RULES[f]
        if len(days) > 1 and not x["repeat"] or len(days) == 1 and x["two_dates"]:
            return False
        if min(days) < x["min_days"] or x["max_days"] is not None and max(days) > x["max_days"]:
            return False
    return True
