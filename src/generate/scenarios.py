"""Fact templates for synthetic notifications, one or more per PRONE-HP issue category.

These are generator settings, not research data: short, plain incidents that fit the
category. Placeholders:
  {P}   the practitioner's name as the notifier wrote it
  {pt}  who was affected, from the notifier's point of view ("the notifier",
        "the notifier's mother", "a patient"); {Pt} is the same, capitalised
  {svc} the kind of contact (appointment, session, hospital stay ...)

`who` says whose point of view the facts are written from:
  "patient"  - the notifier is the patient, a family member or other contact
  "observer" - the notifier is a colleague or employer
`fits` limits a scenario to profession groups; None means any profession.
`also` (optional) lists further categories the facts cover; the record gets them after the
main category, which stays first (the primary category for scoring).
"""

DOC, NUR, MID, DEN, PSY, PHA = "doctor", "nurse", "midwife", "dental", "psych", "pharm"
ALLIED = "allied"
HANDS_ON = {DOC, NUR, MID, DEN, ALLIED}

SCENARIOS = {
    "Physical health": [
        dict(who="patient", fits=None, facts=[
            "{P} looked very unwell and had to sit down twice during {pt}'s {svc}.",
            "{P} said they had been sick for weeks but could not take time off."]),
        dict(who="observer", fits=HANDS_ON, facts=[
            "{P} has had two falls at work in the last month.",
            "{P}'s hands were shaking so much that another staff member had to finish a task for them."]),
    ],
    "Mental health": [
        dict(who="patient", fits=None, facts=[
            "{P} started crying during {pt}'s {svc} and said they could not cope any more.",
            "{P} told {pt} they had not slept properly for days."]),
        dict(who="observer", fits=None, facts=[
            "{P} told a colleague they were having thoughts of harming themselves.",
            "{P} has been confused and forgetful at work for several weeks.",
            "{P} has kept seeing patients despite this."]),
    ],
    "Substance use": [
        dict(who="patient", fits=None, facts=[
            "The notifier smelled alcohol on {P}'s breath during {pt}'s {svc}.",
            "{P}'s speech was slurred."]),
        dict(who="observer", fits={DOC, NUR, MID}, facts=[
            "Staff found {P} asleep in a storeroom during a shift.",
            "Two ampoules of fentanyl went missing from the drug cupboard on a shift {P} worked.",
            "{P} was seen with pinpoint pupils and slurred speech."]),
        dict(who="observer", fits=None, facts=[
            "{P} arrived at work smelling strongly of alcohol.",
            "{P} saw clients that morning before a manager sent them home."]),
    ],
    "Records and reports": [
        dict(who="patient", fits=None, facts=[
            "{P}'s notes say {pt} was examined, but no examination took place.",
            "The notifier found this when they asked for a copy of the records."]),
        dict(who="patient", fits=None, facts=[
            "{P} promised to send a report to {pt}'s insurer but never sent it.",
            "{Pt}'s claim was delayed by three months as a result."]),
        dict(who="observer", fits=None, facts=[
            "{P} wrote up notes for a session that did not happen.",
            "A manager found the notes during an audit."]),
    ],
    "Use or supply of medications": [
        dict(who="patient", fits={DOC, PHA, NUR}, facts=[
            "{P} gave {pt} a packet of sleeping tablets without a prescription.",
            "{P} told {pt} not to mention it to anyone."]),
        dict(who="observer", fits={NUR, MID, PHA, DOC}, facts=[
            "{P} was seen putting leftover patient medication into their own bag.",
            "The medication included oxycodone tablets."]),
    ],
    "Honesty": [
        dict(who="patient", fits=None, facts=[
            "{P} told {pt} they were a specialist, but they are not.",
            "{Pt} paid a specialist fee because of this."]),
        dict(who="observer", fits=None, facts=[
            "{P} billed for appointments with clients who had not attended.",
            "The practice manager found 14 such appointments in one month."]),
    ],
    "Fees and servicing": [
        dict(who="patient", fits=None, facts=[
            "{Pt} was charged $480 for a {svc} that was quoted at $150.",
            "{P} refused to explain the bill when asked."]),
        dict(who="patient", fits=None, facts=[
            "{P} cancelled {pt}'s {svc} three times without notice.",
            "{Pt} was still charged a cancellation fee."]),
    ],
    "Interpersonal behaviour": [
        dict(who="patient", fits=None, facts=[
            "{P} shouted at {pt} in front of other people in the waiting room.",
            "{P} called {pt} a time-waster."]),
        dict(who="patient", fits=None, facts=[
            "{P} made a rude comment about {pt}'s accent.",
            "{P} rolled their eyes when {pt} asked a question."]),
        dict(who="observer", fits=None, facts=[
            "{P} swore at a junior colleague in front of patients.",
            "Two staff members have asked not to work with {P}."]),
    ],
    "Sexual boundaries": [
        dict(who="patient", fits=None, facts=[
            "{P} sent {pt} personal text messages asking to meet for a drink.",
            "The messages started after {pt}'s second {svc}."]),
        dict(who="patient", fits=HANDS_ON, facts=[
            "{P} made comments about {pt}'s body that had nothing to do with the treatment.",
            "{P} did not offer a chaperone."]),
        dict(who="observer", fits=HANDS_ON, facts=[
            "A patient told staff that {P} touched her inappropriately during an examination.",
            "The patient was upset and asked for a different practitioner."]),
    ],
    "Compliance with conditions": [
        dict(who="patient", fits=HANDS_ON, facts=[
            "{P} saw {pt} alone even though a sign in the clinic said a chaperone must be present.",
            "No chaperone was offered."]),
        dict(who="observer", fits=None, facts=[
            "{P} has conditions on their registration that stop them working night shifts.",
            "{P} worked four night shifts last month."]),
    ],
    "Other conduct issues": [
        dict(who="patient", fits=None, facts=[
            "{P} talked about {pt}'s diagnosis with someone else in the waiting room.",
            "{Pt} had not agreed to this."]),
        dict(who="patient", fits=None, facts=[
            "{P} advertised on social media that their treatment cures anxiety.",
            "{P} told {pt} to stop seeing their GP."]),
    ],
    "Prescribing or dispensing": [
        dict(who="patient", fits={DOC}, facts=[
            "{P} prescribed {pt} an antibiotic that {pt} had said they were allergic to.",
            "{Pt} came out in a rash and swelling after the first dose."]),
        dict(who="patient", fits={PHA}, facts=[
            "{P} gave {pt} the wrong strength of blood pressure tablets.",
            "{Pt} felt dizzy for two days before the mistake was found."]),
        dict(who="observer", fits={DOC, PHA}, facts=[
            "{P} prescribed ten times the usual dose of a blood thinner.",
            "A pharmacist noticed before the patient took it."]),
    ],
    "Procedures": [
        dict(who="patient", fits={DEN}, facts=[
            "{P} removed the wrong tooth during {pt}'s {svc}.",
            "{P} did not check the treatment plan first."]),
        # Procedures is the main category; not explaining the risks is also clinical communication
        # [agreed 23 Dec 2026], so the record lists both, Procedures first.
        dict(who="patient", fits={DOC, ALLIED, NUR}, also=["Treatment, communication and other clinical issues"], facts=[
            "{Pt} was left with a large bruise and numbness after a procedure by {P}.",
            "{P} did not explain the risks before starting."]),
        dict(who="observer", fits={DOC, DEN, NUR, MID}, facts=[
            "{P} started a procedure without checking the patient's identity.",
            "The patient needed a second operation to fix the problem."]),
    ],
    "Treatment, communication and other clinical issues": [
        dict(who="patient", fits={DOC, NUR, ALLIED, MID}, facts=[
            "{P} did not examine {pt}'s leg before saying it was nothing serious.",
            "{Pt} went to an emergency department two days later and was found to have a blood clot."]),
        dict(who="patient", fits=None, facts=[
            "{P} did not explain the results of {pt}'s tests.",
            "{Pt} only found out about the results from another clinic."]),
        dict(who="patient", fits={PSY}, facts=[
            "{P} spent most of {pt}'s {svc} talking about their own problems.",
            "{P} fell asleep for a few minutes during the {svc}."]),
        dict(who="observer", fits=None, facts=[
            "{P} did not act on a patient's abnormal test result for three weeks.",
            "The patient became seriously unwell and was admitted to hospital."]),
    ],
}

# Not registered: a person presenting as a practitioner who is not on the register
NOT_REGISTERED = dict(issue="Other conduct issues", facts=[
    "{P} said they were a registered psychologist.",
    "{P} ran sessions from a room above a shop in {suburb}.",
    "{P} charged {pt} $200 a session."])

# Lay words the notifier uses for each profession group, and for doctors by specialty
LAY_PROFESSION = {
    "General practice": ["GP", "doctor"], "Surgery": ["surgeon"],
    "Obstetrics and gynaecology": ["obstetrician", "gynaecologist"], "Physician": ["specialist", "doctor"],
    "Psychiatry": ["psychiatrist"], "Anaesthesia": ["anaesthetist"], "Radiology": ["radiologist"],
    "Emergency and ICU": ["emergency doctor", "doctor"], "Non-clinical": ["doctor"],
    "Non-specialist": ["doctor", "hospital doctor"],
    "Nurse": ["nurse"], "Midwife": ["midwife"], "Dental practitioner": ["dentist"],
    "Psychologist": ["psychologist"], "Pharmacist": ["pharmacist", "chemist"],
    "Aboriginal and Torres Strait Islander health practitioner": ["health worker"],
    "Chinese medicine practitioner": ["acupuncturist", "Chinese medicine practitioner"],
    "Chiropractor": ["chiro", "chiropractor"], "Medical radiation practitioner": ["radiographer"],
    "Occupational therapist": ["OT", "occupational therapist"], "Optometrist": ["optometrist"],
    "Osteopath": ["osteo", "osteopath"], "Physiotherapist": ["physio", "physiotherapist"],
    "Podiatrist": ["podiatrist"],
}
SERVICE = {DOC: "appointment", NUR: "hospital stay", MID: "labour", DEN: "dental appointment",
           PSY: "session", PHA: "visit to the pharmacy", ALLIED: "appointment"}
RELATIVES = ["mother", "father", "son", "daughter", "husband", "wife", "partner",
             "grandmother", "brother", "sister"]
OTHER_CONTACTS = ["a friend the notifier cares for", "a resident the notifier visits",
                  "a client the notifier supports"]


def group_of(profession: str) -> str:
    return {"Medical practitioner": DOC, "Nurse": NUR, "Midwife": MID, "Dental practitioner": DEN,
            "Psychologist": PSY, "Pharmacist": PHA}.get(profession, ALLIED)
