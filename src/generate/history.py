"""Step 2: synthetic complaint history -> data/synthetic/complaint_history.csv

Simulates complaints month by month from 1 July 2020 to 30 June 2025. Each practitioner's
monthly rate is a baseline times the PRONE-HP hazard ratios for sex, age band, remoteness,
profession/specialty, number of prior complaints, and the issues of any complaints in the
last 12 months. Prior complaints raise the rate, so complaints cluster on a few people.
The baseline is calibrated so the overall rate matches the paper's 17.2 per 1,000
person-years.

NSW and QLD practitioners then lose most of their rows (complaints handled by the HPCA/HCCC
and OHO are not in Ahpra's data). Practitioners with a restrictive-action outcome have
registration_status set to "Registered with conditions" in practitioners.csv.

Run: python -m src.generate.history   (needs practitioners.csv)
"""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd

from . import config as C

PROF_HR = {(p[0], p[1]): p[3] for p in C.PROFESSIONS}
AGE_HR = {b[0]: b[4] for b in C.AGE_BANDS}
REM_HR = {r[0]: r[2] for r in C.REMOTENESS}
PRIOR_HR = np.array([C.PRIOR_COMPLAINTS[k][0] for k in range(8)])
ISSUE_P = np.array([i[2] for i in C.ISSUES], dtype=float)
ISSUE_P /= ISSUE_P.sum()
ISSUE_HR_ARR = np.array([i[3] for i in C.ISSUES])


def month_start(m: int) -> date:
    y, mo = divmod(C.HISTORY_START.month - 1 + m, 12)
    return date(C.HISTORY_START.year + y, mo + 1, 1)


def static_hr(pracs: pd.DataFrame) -> np.ndarray:
    key = pracs.specialty.where(pracs.profession == "Medical practitioner", pracs.subtype)
    prof = np.array([PROF_HR[(p, k)] for p, k in zip(pracs.profession, key)])
    sex = np.where(pracs.sex == "M", C.SEX_HR["M"], C.SEX_HR["F"])
    age = pracs.age_band.map(AGE_HR).to_numpy()
    rem = pracs.remoteness.map(REM_HR).to_numpy()
    return prof * sex * age * rem


def simulate(h0: np.ndarray, base: float, seed: int, record: bool = False):
    """Returns (total complaints, list of (practitioner index, month, issue index))."""
    rng = np.random.default_rng(seed)
    n = len(h0)
    count = np.zeros(n, dtype=int)
    recent = np.full((n, len(C.ISSUES)), -999)  # last month each issue was raised
    events = []
    for m in range(C.HISTORY_MONTHS):
        active = (m - recent) < 12
        issue_mult = np.where(active, ISSUE_HR_ARR, 1.0).prod(axis=1)
        lam = base * h0 * PRIOR_HR[np.minimum(count, 7)] * issue_mult
        hit = rng.random(n) < 1 - np.exp(-lam / 12)
        issues = rng.choice(len(C.ISSUES), size=n, p=ISSUE_P)
        for i in np.flatnonzero(hit):
            count[i] += 1
            recent[i, issues[i]] = m
            if record:
                events.append((i, m, issues[i]))
    return count.sum(), events


def calibrate(h0: np.ndarray, seed: int) -> float:
    """Bisection on the log baseline so total complaints match the paper's overall rate.
    The same random stream is used in each trial, so the result is deterministic."""
    target = C.TARGET_RATE_PER_PY * len(h0) * C.HISTORY_MONTHS / 12
    lo, hi = np.log(1e-5), np.log(1e-1)
    for _ in range(30):
        mid = (lo + hi) / 2
        total, _ = simulate(h0, np.exp(mid), seed)
        lo, hi = (mid, hi) if total < target else (lo, mid)
    return float(np.exp((lo + hi) / 2))


def build_history(pracs: pd.DataFrame, seed: int = C.SEED):
    """Returns (full history, history as held by Ahpra, baseline rate)."""
    h0 = static_hr(pracs)
    base = calibrate(h0, seed + 1)
    _, events = simulate(h0, base, seed + 1, record=True)
    rng = np.random.default_rng(seed + 2)
    rows = []
    out_names = [o[0] for o in C.OUTCOMES]
    out_p = np.array([o[1] for o in C.OUTCOMES], float)
    out_p /= out_p.sum()
    for i, m, k in events:
        start = month_start(m)
        days = (month_start(m + 1) - start).days
        rows.append({
            "practitioner_id": pracs.practitioner_id.iat[i],
            "date_received": (start + timedelta(days=int(rng.integers(days)))).isoformat(),
            "notifier_type": "mandatory" if rng.random() < C.MANDATORY_SHARE else "voluntary",
            "issue_category": C.ISSUE_NAMES[k],
            "outcome": str(rng.choice(out_names, p=out_p)),
        })
    full = pd.DataFrame(rows).sort_values(["date_received", "practitioner_id"], kind="stable").reset_index(drop=True)
    full.insert(0, "complaint_id", [f"C{j + 1:05d}" for j in range(len(full))])

    state = full.practitioner_id.map(pracs.set_index("practitioner_id").state)
    keep = ~state.isin(C.PARTIAL_COVERAGE_STATES) | (rng.random(len(full)) < C.PARTIAL_COVERAGE_KEEP)
    held = full[keep].reset_index(drop=True)
    return full, held, base


def apply_registration_status(pracs: pd.DataFrame, full: pd.DataFrame) -> pd.DataFrame:
    pracs = pracs.copy()
    restricted = set(full.loc[full.outcome == "Restrictive action", "practitioner_id"])
    pracs.loc[pracs.practitioner_id.isin(restricted), "registration_status"] = "Registered with conditions"
    return pracs


def main():
    pracs = pd.read_csv(C.PRACTITIONERS_CSV, dtype=str, keep_default_na=False)
    full, held, base = build_history(pracs)
    held.to_csv(C.HISTORY_CSV, index=False)
    apply_registration_status(pracs, full).to_csv(C.PRACTITIONERS_CSV, index=False)
    per = held.practitioner_id.value_counts()
    print(f"history: {len(full)} complaints simulated (baseline {base:.5f}/yr), "
          f"{len(held)} held after the NSW/QLD gap -> {C.HISTORY_CSV.relative_to(C.ROOT)}")
    print(f"  practitioners with any: {len(per)}; with 3 or more: {(per >= 3).sum()}; max: {per.max()}")


if __name__ == "__main__":
    main()
