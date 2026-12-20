"""Step 1: synthetic practitioners -> data/synthetic/practitioners.csv

Run: python -m src.generate.practitioners
"""
from __future__ import annotations

from datetime import timedelta

import numpy as np
import pandas as pd
from faker import Faker

from . import config as C

# [ASSUMPTION] name origin mix, chosen to give a diverse register. Faker supplies the
# names; the small hand-written lists cover groups whose Faker locales use other scripts.
NAME_SOURCES = [("en_AU", 0.60), ("en_IN", 0.10), ("zh_CN", 0.10), ("vi_VN", 0.06),
                ("it_IT", 0.04), ("id_ID", 0.03), ("hand", 0.07)]
HAND_NAMES = {
    "M": ["Omar", "Yusuf", "Karim", "Nikos", "Giorgos", "Tevita", "Sione", "Kwame", "Chinedu", "Mehmet"],
    "F": ["Layla", "Amira", "Fatima", "Eleni", "Despina", "Mele", "Losana", "Amara", "Ngozi", "Ayse"],
    "last": ["Haddad", "Khoury", "Nasser", "Papadopoulos", "Georgiou", "Tuipulotu", "Fifita",
             "Mensah", "Okafor", "Yilmaz", "Demir", "Hussein", "Karam", "Christodoulou"],
}
# Common English nicknames, used for preferred_name. Generator setting, not data.
NICKNAMES = {
    "Robert": ["Bob", "Rob"], "William": ["Bill", "Will"], "Elizabeth": ["Liz", "Beth"],
    "Katherine": ["Kate"], "Catherine": ["Cate"], "Margaret": ["Maggie"], "James": ["Jim", "Jimmy"],
    "Michael": ["Mike"], "Christopher": ["Chris"], "Jennifer": ["Jen"], "Jessica": ["Jess"],
    "Matthew": ["Matt"], "Daniel": ["Dan"], "Thomas": ["Tom"], "Benjamin": ["Ben"],
    "Samuel": ["Sam"], "Joseph": ["Joe"], "Anthony": ["Tony"], "Nicholas": ["Nick"],
    "Andrew": ["Andy"], "Alexander": ["Alex"], "Rebecca": ["Bec"], "Victoria": ["Tori"],
    "Patricia": ["Trish"], "Deborah": ["Deb"], "Stephanie": ["Steph"], "Jonathan": ["Jon"],
    "Timothy": ["Tim"], "Richard": ["Rick"], "Edward": ["Ed"], "David": ["Dave"],
    "Steven": ["Steve"], "Stephen": ["Steve"], "Gregory": ["Greg"], "Peter": ["Pete"],
    "Kimberly": ["Kim"], "Samantha": ["Sam"], "Alexandra": ["Lexi"], "Emily": ["Em"],
    "Charlotte": ["Charlie"], "Olivia": ["Liv"], "Isabella": ["Bella"], "Abigail": ["Abby"],
    "Madison": ["Maddie"], "Natalie": ["Nat"], "Susan": ["Sue"], "Joshua": ["Josh"],
    "Zachary": ["Zac"], "Nathan": ["Nate"], "Kenneth": ["Ken"], "Ronald": ["Ron"],
    "Donald": ["Don"], "Raymond": ["Ray"], "Phillip": ["Phil"], "Philip": ["Phil"],
    "Jacqueline": ["Jacqui"], "Christine": ["Chris"], "Melissa": ["Mel"], "Amanda": ["Mandy"],
    "Kathleen": ["Kath"], "Rachel": ["Rach"], "Gabriel": ["Gabe"], "Frederick": ["Fred"],
}
ANGLO_PREFERRED = {"M": ["Kevin", "Jason", "Eric", "Tony", "Sam", "Ben"],
                   "F": ["Grace", "Amy", "Lily", "Vivian", "Jenny", "Cindy"]}

# Workplace kinds by profession (generator setting)
WORKPLACE_KIND = {
    "General practice": ["Medical Centre", "Family Practice", "Medical Clinic"],
    "Non-specialist": ["Hospital"], "Surgery": ["Hospital", "Private Hospital"],
    "Obstetrics and gynaecology": ["Hospital", "Women's Health Clinic"],
    "Physician": ["Hospital", "Specialist Centre"], "Psychiatry": ["Hospital", "Mental Health Clinic"],
    "Anaesthesia": ["Hospital", "Private Hospital"], "Radiology": ["Radiology", "Hospital"],
    "Emergency and ICU": ["Hospital"], "Non-clinical": ["Health Service"],
    "Nurse": ["Hospital", "Aged Care", "Medical Centre"], "Midwife": ["Hospital", "Birth Centre"],
    "Dental practitioner": ["Dental"], "Psychologist": ["Psychology", "Counselling Centre"],
    "Pharmacist": ["Pharmacy", "Chemist"],
    "Aboriginal and Torres Strait Islander health practitioner": ["Aboriginal Health Service"],
    "Chinese medicine practitioner": ["Acupuncture Clinic", "Chinese Medicine Centre"],
    "Chiropractor": ["Chiropractic"], "Medical radiation practitioner": ["Radiology", "Hospital"],
    "Occupational therapist": ["Hospital", "Therapy Services"], "Optometrist": ["Optometrists", "Eyecare"],
    "Osteopath": ["Osteopathy"], "Physiotherapist": ["Physiotherapy", "Sports Physio"],
    "Podiatrist": ["Podiatry", "Foot Clinic"],
}
HOSPITAL_SUFFIX = ["Hospital", "District Hospital", "Private Hospital"]


def allocate(weights, total):
    """Largest-remainder allocation of `total` items over `weights`."""
    w = np.asarray(weights, dtype=float)
    raw = w / w.sum() * total
    n = np.floor(raw).astype(int)
    for i in np.argsort(-(raw - n), kind="stable")[: total - n.sum()]:
        n[i] += 1
    return n


def _fakers(seed):
    out = {}
    for i, (loc, _) in enumerate(NAME_SOURCES):
        if loc != "hand":
            f = Faker(loc)
            f.seed_instance(seed + i)
            out[loc] = f
    return out


def _name(rng, fakers, sex):
    src = rng.choice([s for s, _ in NAME_SOURCES], p=[w for _, w in NAME_SOURCES])
    if src == "hand":
        return str(rng.choice(HAND_NAMES[sex])), str(rng.choice(HAND_NAMES["last"])), src
    f = fakers[src]
    if src == "zh_CN":
        return f.first_romanized_name(), f.last_romanized_name(), src
    first = f.first_name_male() if sex == "M" else f.first_name_female()
    return first, f.last_name(), src


def _preferred(rng, first, src, sex):
    if first in NICKNAMES and rng.random() < 0.5:
        return str(rng.choice(NICKNAMES[first]))
    if src in ("zh_CN", "vi_VN") and rng.random() < 0.2:
        return str(rng.choice(ANGLO_PREFERRED[sex]))
    return ""


def build_suburbs(rng, suburb_faker):
    """Made-up suburbs per state (Faker en_AU city names are invented, e.g. 'East Jonathan').
    Each suburb gets a remoteness class drawn from the Table 1 shares."""
    suburbs, remoteness, used = {}, {}, set()
    for state, share in C.STATES:
        names = []
        while len(names) < max(6, share * 2):
            s = suburb_faker.city()
            if s not in used:
                used.add(s)
                names.append(s)
        n_rem = allocate([r[1] for r in C.REMOTENESS], len(names))
        classes = [r[0] for r, n in zip(C.REMOTENESS, n_rem) for _ in range(n)]
        rng.shuffle(classes)
        remoteness.update(zip(names, classes))
        suburbs[state] = names
    return suburbs, remoteness


def workplace_for(rng, kind_key, suburb, surname):
    kind = str(rng.choice(WORKPLACE_KIND[kind_key]))
    if kind == "Hospital":
        return f"{suburb} {rng.choice(HOSPITAL_SUFFIX)}"
    if kind in ("Pharmacy", "Chemist") and rng.random() < 0.4:
        return f"{surname}'s {kind} {suburb}"
    return f"{suburb} {kind}"


def build_practitioners(seed: int = C.SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    fakers = _fakers(seed)
    suburb_faker = Faker("en_AU")
    suburb_faker.seed_instance(seed + 99)
    suburbs, remoteness = build_suburbs(rng, suburb_faker)

    # Profession/specialty rows, allocated exactly from Table 1 counts
    counts = allocate([p[2] for p in C.PROFESSIONS], C.N_PRACTITIONERS)
    prof_rows = [p for p, n in zip(C.PROFESSIONS, counts) for _ in range(n)]
    rng.shuffle(prof_rows)

    states = allocate([s for _, s in C.STATES], C.N_PRACTITIONERS)
    state_list = [st for (st, _), n in zip(C.STATES, states) for _ in range(n)]
    rng.shuffle(state_list)

    # A shared pool of workplaces per (state, kind key) so colleagues work together
    pool: dict[tuple, list[tuple[str, str]]] = {}

    rows, reg_used = [], set()
    for i, (prof, spec, _, _, _, prefix) in enumerate(prof_rows):
        sex = "M" if rng.random() < C.MALE_SHARE else "F"
        first, last, src = _name(rng, fakers, sex)
        band = C.AGE_BANDS[rng.choice(len(C.AGE_BANDS), p=np.array([b[3] for b in C.AGE_BANDS]) / sum(b[3] for b in C.AGE_BANDS))]
        age_days = int(rng.integers(band[1] * 365 + 1, (band[2] + 1) * 365 - 1))
        dob = C.REFERENCE_DATE - timedelta(days=age_days)
        state = state_list[i]
        while True:
            reg = f"{prefix}99{rng.integers(0, 10**8):08d}"
            if reg not in reg_used:
                reg_used.add(reg)
                break
        kind_key = spec if prof == "Medical practitioner" else prof
        key = (state, kind_key)
        if pool.get(key) and rng.random() < 0.6:
            practice, suburb = pool[key][int(rng.integers(len(pool[key])))]
        else:
            suburb = str(rng.choice(suburbs[state]))
            practice = workplace_for(rng, kind_key, suburb, last)
            pool.setdefault(key, []).append((practice, suburb))
        rows.append({
            "practitioner_id": f"P{i + 1:05d}",
            "registration_number": reg,
            "first_name": first, "last_name": last,
            "preferred_name": _preferred(rng, first, src, sex),
            "sex": sex,
            "date_of_birth": dob.isoformat(),
            "age_band": band[0],
            "profession": prof,
            "specialty": spec if prof == "Medical practitioner" else "",
            "subtype": spec if prof in ("Nurse", "Dental practitioner") else "",
            "state": state, "suburb": suburb, "remoteness": remoteness[suburb],
            "practice_name": practice,
            "registration_status": "Registered",  # set by history.py from outcomes
            "complaint_history_coverage": "partial" if state in C.PARTIAL_COVERAGE_STATES else "full",
        })
    df = pd.DataFrame(rows)
    df = plant_duplicate_names(df, rng)
    return df


def plant_duplicate_names(df: pd.DataFrame, rng) -> pd.DataFrame:
    """10 pairs share first + last name: 4 same profession and state, 3 same profession
    different state, 3 different profession same state. Partners share sex so the
    first name stays plausible."""
    df = df.copy()
    taken = set()
    plans = [("same_prof_same_state", 4), ("same_prof_diff_state", 3), ("diff_prof_same_state", 3)]
    pair_no = 0
    order = rng.permutation(len(df))
    for kind, n in plans:
        made = 0
        for a in order:
            if made == n:
                break
            if a in taken:
                continue
            ra = df.iloc[a]
            cand = df[(df.index != a) & (df.sex == ra.sex) & (~df.index.isin(taken))]
            if kind == "same_prof_same_state":
                cand = cand[(cand.profession == ra.profession) & (cand.state == ra.state)]
            elif kind == "same_prof_diff_state":
                cand = cand[(cand.profession == ra.profession) & (cand.state != ra.state)]
            else:
                cand = cand[(cand.profession != ra.profession) & (cand.state == ra.state)]
            if cand.empty:
                continue
            b = int(rng.choice(cand.index))
            df.loc[b, ["first_name", "last_name"]] = [ra.first_name, ra.last_name]
            df.loc[b, "preferred_name"] = df.loc[a, "preferred_name"]
            pair_no += 1
            df.loc[[a, b], "duplicate_name_group"] = f"D{pair_no:02d}"
            taken.update([a, b])
            made += 1
    df["duplicate_name_group"] = df["duplicate_name_group"].fillna("")
    return df


def main():
    C.DATA_DIR.mkdir(parents=True, exist_ok=True)
    df = build_practitioners()
    df.to_csv(C.PRACTITIONERS_CSV, index=False)
    print(f"practitioners: {len(df)} rows -> {C.PRACTITIONERS_CSV.relative_to(C.ROOT)}")


if __name__ == "__main__":
    main()
