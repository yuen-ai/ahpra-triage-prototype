"""Shared constants for the synthetic data generator.

Every number here is tagged with where it came from:
  [PRONE-HP T1]  Spittal, Bismark & Studdert 2019, Table 1 (counts or shares)
  [PRONE-HP T2]  same paper, Table 2 (hazard ratios and PRONE-HP points)
  [2016 paper]   Spittal, Studdert, Paterson & Bismark 2016, BMC Med 14:198
  [Ahpra]        Ahpra's public registration number format
  [ASSUMPTION]   not in either paper; agreed with the project owner on 20 Dec 2026
                 or chosen as a generator setting. Listed in data/synthetic/README.md.
  [TESTING]      chosen on 23 Dec 2026 to give the triage tests enough cases, not to
                 match real-world rates. Listed in data/synthetic/README.md.
"""
from datetime import date
from pathlib import Path

SEED = 20251231

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data" / "synthetic"
NOTIFICATIONS_DIR = DATA_DIR / "notifications"
CACHE_DIR = DATA_DIR / ".cache"
PRACTITIONERS_CSV = DATA_DIR / "practitioners.csv"
HISTORY_CSV = DATA_DIR / "complaint_history.csv"

N_PRACTITIONERS = 2000
REFERENCE_DATE = date(2025, 7, 1)     # history runs for 5 years before this
HISTORY_START = date(2020, 7, 1)
HISTORY_MONTHS = 60

# ---------------------------------------------------------------------------
# Professions [PRONE-HP T1 counts] with hazard ratio and points [PRONE-HP T2]
# and Ahpra registration prefix [Ahpra]. (profession, subtype/specialty) -> ...
# Doctors carry a specialty; nurses and dental carry a subtype because the
# paper scores RN/EN and dentist/other dental separately.
# ---------------------------------------------------------------------------
PROFESSIONS = [
    # profession, specialty_or_subtype, T1 count, HR, points, prefix
    ("Medical practitioner", "General practice", 25347, 11.2, 14, "MED"),
    ("Medical practitioner", "Surgery", 6817, 13.3, 16, "MED"),
    ("Medical practitioner", "Obstetrics and gynaecology", 1956, 16.2, 17, "MED"),
    ("Medical practitioner", "Physician", 11310, 9.3, 13, "MED"),
    ("Medical practitioner", "Psychiatry", 3508, 16.1, 17, "MED"),
    ("Medical practitioner", "Anaesthesia", 4699, 5.1, 10, "MED"),
    ("Medical practitioner", "Radiology", 2545, 6.2, 11, "MED"),
    ("Medical practitioner", "Emergency and ICU", 2479, 5.3, 10, "MED"),
    ("Medical practitioner", "Non-clinical", 2285, 4.7, 9, "MED"),
    ("Medical practitioner", "Non-specialist", 43177, 7.0, 12, "MED"),
    ("Nurse", "Registered nurse", 319912, 1.8, 4, "NMW"),
    ("Nurse", "Enrolled nurse", 72535, 1.8, 4, "NMW"),
    ("Midwife", "", 45014, 1.0, 0, "NMW"),
    ("Dental practitioner", "Dentist or dental prosthetist", 18120, 11.5, 15, "DEN"),
    ("Dental practitioner", "Other dental practitioner", 4465, 3.1, 7, "DEN"),
    ("Psychologist", "", 34509, 6.0, 11, "PSY"),
    ("Pharmacist", "", 30778, 5.6, 10, "PHA"),
    ("Aboriginal and Torres Strait Islander health practitioner", "", 595, 4.6, 9, "ATS"),
    ("Chinese medicine practitioner", "", 4766, 3.0, 7, "CMR"),
    ("Chiropractor", "", 5135, 6.5, 11, "CHI"),
    ("Medical radiation practitioner", "", 16103, 1.0, 0, "MRP"),  # reference group
    ("Occupational therapist", "", 18494, 1.5, 2, "OCC"),
    ("Optometrist", "", 5119, 3.1, 7, "OPT"),
    ("Osteopath", "", 2102, 2.6, 6, "OST"),
    ("Physiotherapist", "", 28940, 1.6, 3, "PHY"),
    ("Podiatrist", "", 4705, 4.2, 9, "POD"),
]
# Paramedics joined the scheme in 2018, after the paper's data, so they are left out.

# Sex [PRONE-HP T1: 22.4% male overall; ASSUMPTION: same share in every profession]
MALE_SHARE = 0.224
SEX_HR = {"F": 1.0, "M": 1.5}
SEX_POINTS = {"F": 0, "M": 2}

# Age bands [PRONE-HP T1 shares, T2 HR/points]. The paper bands age in 2010;
# [ASSUMPTION] the same bands are reused as age on 1 July 2025.
AGE_BANDS = [
    # label, min age, max age, T1 share %, HR, points
    ("<=25", 22, 25, 6.4, 1.0, 0),
    ("26-35", 26, 35, 24.8, 1.0, 0),
    ("36-45", 36, 45, 21.7, 1.5, 3),
    ("46-55", 46, 55, 21.6, 1.8, 4),
    ("56-65", 56, 65, 19.3, 1.8, 4),
    ("66-75", 66, 75, 6.2, 2.1, 4),
]

# Practice location remoteness [PRONE-HP T1 shares, T2 HR/points]
REMOTENESS = [
    ("Major city", 74.7, 1.0, 0),
    ("Inner/outer regional", 23.9, 1.1, 1),
    ("Remote/very remote", 1.5, 1.3, 2),
]

# State mix [ASSUMPTION: rough placeholder chosen by the project owner, not real figures]
STATES = [("NSW", 31), ("VIC", 26), ("QLD", 20), ("WA", 10), ("SA", 7), ("TAS", 2), ("ACT", 2), ("NT", 2)]
PARTIAL_COVERAGE_STATES = {"NSW", "QLD"}
# [ASSUMPTION] share of NSW/QLD history rows kept in Ahpra's data
PARTIAL_COVERAGE_KEEP = 0.20

# Prior complaints [PRONE-HP T2]: count -> (HR, points); 7 means 7 or more
PRIOR_COMPLAINTS = {0: (1.0, 0), 1: (2.6, 6), 2: (4.0, 8), 3: (5.1, 10), 4: (6.8, 12),
                    5: (6.7, 12), 6: (7.9, 12), 7: (12.0, 15)}

# Complaint issue categories: the paper's 14, in its 3 domains.
# domain, category, T1 count, HR if a complaint of this type in last 12 months [T2], points [T2]
ISSUES = [
    ("Health", "Physical health", 492, 1.7, 3),
    ("Health", "Mental health", 1266, 3.3, 7),
    ("Health", "Substance use", 1462, 4.2, 9),
    ("Conduct", "Records and reports", 2293, 1.6, 3),
    ("Conduct", "Use or supply of medications", 1039, 2.2, 5),
    ("Conduct", "Honesty", 520, 3.6, 8),
    ("Conduct", "Fees and servicing", 1094, 1.7, 3),
    ("Conduct", "Interpersonal behaviour", 3669, 1.8, 3),
    ("Conduct", "Sexual boundaries", 1173, 2.4, 5),
    ("Conduct", "Compliance with conditions", 438, 1.4, 2),
    ("Conduct", "Other conduct issues", 3573, 2.0, 4),
    ("Performance", "Prescribing or dispensing", 2335, 1.6, 3),
    ("Performance", "Procedures", 2290, 1.5, 3),
    ("Performance", "Treatment, communication and other clinical issues", 16795, 1.4, 2),
]
ISSUE_NAMES = [i[1] for i in ISSUES]
ISSUE_HR = {i[1]: i[3] for i in ISSUES}

# Overall complaint rate [PRONE-HP: 39,575 complaints / 2,305,763 person-years].
# v0.1 calibrated to this; it left only 70 of 2,000 practitioners with any history.
TARGET_RATE_PER_PY = 39575 / 2305763

# [TESTING] From v0.2 the baseline is calibrated so this share of practitioners has at least
# one complaint in the full simulated history (about 30% after the NSW/QLD gap). The hazard
# ratios still decide who gets complaints, so the paper's risk pattern is kept.
TARGET_SHARE_WITH_HISTORY = 0.40
# [TESTING] No practitioner gets more than this many complaints in the 5 years. Without a cap
# the prior-complaint hazard ratios run away at the higher rate (one person reached 58).
MAX_COMPLAINTS_PER_PRACTITIONER = 12

# High-risk issues [design doc]; "impairment" = Mental health + Physical health
# [ASSUMPTION agreed 20 Dec 2026]. Any mandatory notification is also high risk.
HIGH_RISK_ISSUES = {"Sexual boundaries", "Substance use", "Mental health", "Physical health",
                    "Honesty", "Use or supply of medications"}

# Outcomes of closed notifications [2016 paper: 68% / 11% / 11% / 10% of 7,898]
OUTCOMES = [("No further action", 5363), ("Caution, reprimand or fine", 850),
            ("Referred to another body", 867), ("Restrictive action", 818)]

# Share of mandatory notifications [ASSUMPTION: 9%, from the design doc's 8.8%]
MANDATORY_SHARE = 0.09

# Notifier roles for voluntary notifications [2016 paper sources: patient or relative 33.0%,
# complaints commissioner 30.2% (counted here as patient or relative), fellow practitioner 13.0%,
# employer 9.5%, other agency + self + unknown 14.3%].
# [ASSUMPTION] patient vs family member split 65:35.
VOLUNTARY_ROLES = [("patient", 63.2 * 0.65), ("family member", 63.2 * 0.35),
                   ("colleague", 13.0), ("employer", 9.5), ("other", 14.3)]
# Mandatory notifications come from a fellow practitioner or an employer [2016 paper text],
# in the same 13.0 : 9.5 ratio.
MANDATORY_ROLES = [("colleague", 13.0), ("employer", 9.5)]

HARD_CASE_TYPES = [
    "typo_in_name", "nickname_only", "first_name_and_clinic_only",
    "missing_registration_number", "wrong_registration_number",
    "same_name_ambiguity", "multiple_practitioners", "notifier_is_employer",
    "refers_to_earlier_incident", "nsw_or_qld_practitioner", "practitioner_not_registered",
]

# Generation settings for notification text
# [TESTING, agreed 23 Dec 2026] Two writers, so triage accuracy can be compared on text from
# each and any advantage on a model's own writing can be measured. Each set, and each sampling
# band inside it, is split as evenly as possible between them (text.assign_writers).
WRITER_MODELS = ("claude-opus-5-5", "claude-sonnet-5-6")
# One checker for every text, so the check does not differ between the halves
CHECK_MODEL = "claude-opus-5-5"
# US$ per million input / output tokens, from the Claude pricing docs on 23 Dec 2026.
# Used only to print an estimated cost in generation_log.json.
PRICES = {"claude-opus-5-6": (4.0, 20.0), "claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-6": (2.0, 10.0), "claude-sonnet-5-5": (2.0, 10.0)}
EFFORT = "low"
TEXT_PROMPT_VERSION = "text-v1"
CHECK_PROMPT_VERSION = "check-v2"  # v2 also shows the checker the practitioner details
RETRY_WORD_CAP = 420  # a retry after an over-length draft is told to stay under this
MAX_REGENERATIONS = 2
MIN_WORDS, MAX_WORDS = 80, 500

# Notification set sizes [TESTING, agreed 23 Dec 2026]
SET_SIZES = {"representative": 200, "hard_cases": 50, "stress_test": 50}

# [TESTING, agreed 23 Dec 2026] The representative set draws the same number of subjects from
# each of these bands of approximate PRONE-HP points (history.approx_points), so the fast track
# and escalation both get enough cases. Upper bounds; the last band is open.
SAMPLING_BANDS = [("<=4", 4), ("5-14", 14), ("15-24", 24), ("25-34", 34), ("35+", None)]

# ---------------------------------------------------------------------------
# Online form rendering (render_channels.py) [TESTING, agreed 23 Dec 2026]
# The field list approximates Ahpra's published "Raise a concern" steps and information
# requirements; it has not been checked against the live form.
# ---------------------------------------------------------------------------
FORM_MODEL_VERSION = "v0.2-approx"  # v0.2: witnesses, consent and raised-elsewhere no longer contradict the narrative
FORM_TEXT_PROMPT_VERSION = "form-text-v1"
FORM_CHECK_PROMPT_VERSION = "form-check-v1"
FORM_MIN_WORDS, FORM_MAX_WORDS = 40, 400
FORM_RETRY_WORD_CAP = 280
# [ASSUMPTION] how often notifiers fill fields inconsistently (per record, seeded)
FORM_ANONYMOUS_SHARE = 0.08          # patients, family and others who choose to stay anonymous
FORM_CLINIC_IN_NAME_SHARE = 0.05     # the clinic name typed into the practitioner name field
FORM_WRONG_PROFESSION_SHARE = 0.06   # a wrong profession (e.g. "nurse" for a doctor)
FORM_DATE_RANGE_SHARE = 0.10         # a month or range typed instead of the date
# Planted field/narrative disagreements (new hard-case type field_narrative_mismatch), per set
FORM_MISMATCHES = {"representative": 4, "hard_cases": 4}

# ---------------------------------------------------------------------------
# Extraction step (src/extract) [decided 23 Dec 2026]
# ---------------------------------------------------------------------------
EXTRACT_MODEL = "claude-opus-5-6"   # wrote none of the test data
EXTRACT_EFFORT = "medium"           # the model's default; revisit after the baseline
EXTRACT_PROMPT_VERSION = "extract-v3"  # v2: one primary issue plus other_issues; v3: coding rules, vague-but-consistent fields are not conflicts
EVAL_RESULTS_DIR = ROOT / "evals" / "results"
