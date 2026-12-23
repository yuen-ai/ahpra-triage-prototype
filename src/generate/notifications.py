"""Step 3: ground-truth records for new notifications ->
data/synthetic/notifications/{representative,hard_cases,stress_test}.jsonl

Each line is one truth record. The text step (text.py) later adds `text` and
`generation`; the check step (check.py) adds `fact_check`.

Run: python -m src.generate.notifications   (needs practitioners.csv and complaint_history.csv)
"""
from __future__ import annotations

import json
from datetime import date, timedelta

import numpy as np
import pandas as pd

from . import config as C
from . import history as H
from . import scenarios as S
from .practitioners import NICKNAMES

SET_SIZES = C.SET_SIZES
RECEIVED_FROM, RECEIVED_TO = date(2025, 7, 1), date(2025, 11, 30)
MANDATORY_ISSUES = {"Substance use", "Mental health", "Physical health", "Sexual boundaries",
                    "Treatment, communication and other clinical issues", "Procedures",
                    "Prescribing or dispensing"}  # grounds for mandatory notification under the National Law
ISSUE_W = {i[1]: i[2] for i in C.ISSUES}
ALL_NICKS = {n for v in NICKNAMES.values() for n in v}
# Generated fields kept when a truth record is rebuilt unchanged (text.py, check.py, render_channels.py)
KEPT_ON_REBUILD = ("legacy_text", "legacy_generation", "legacy_fact_check", "channel", "form")
# Truth fields no writer sees: changing only these keeps the generated text
LABEL_ONLY_KEYS = {"issue_categories", "high_risk_issue"}

# Hard-case recipes: each list is one notification; every type appears at least once.
# The list is repeated in order until the hard-case set reaches SET_SIZES["hard_cases"].
HARD_CASES = [
    ["typo_in_name"],
    ["typo_in_name", "nsw_or_qld_practitioner"],
    ["nickname_only"],
    ["first_name_and_clinic_only"],
    ["missing_registration_number", "notifier_is_employer"],
    ["wrong_registration_number"],
    ["same_name_ambiguity"],
    ["same_name_ambiguity", "missing_registration_number"],
    ["multiple_practitioners"],
    ["multiple_practitioners", "notifier_is_employer"],
    ["notifier_is_employer"],
    ["refers_to_earlier_incident"],
    ["refers_to_earlier_incident", "nickname_only"],
    ["nsw_or_qld_practitioner"],
    ["practitioner_not_registered"],
]


def fmt(d: date) -> str:
    return f"{d.day} {d:%B %Y}"


def when_text(incidents: list[date]) -> str:
    return fmt(incidents[0]) if len(incidents) == 1 else f"{fmt(incidents[0])} and again on {fmt(incidents[1])}"


class Builder:
    def __init__(self, pracs: pd.DataFrame, full: pd.DataFrame, held: pd.DataFrame, base: float, seed: int):
        self.p = pracs.reset_index(drop=True)
        self.full, self.held = full, held
        self.rng = np.random.default_rng(seed)
        self.by_id = self.p.set_index("practitioner_id")
        self.weights = self._current_rates(base)
        self.points = H.approx_points(self.p, held)
        self.band = self.points.map(H.band_of)
        self.last_names = set(self.p.last_name)
        self.regs = set(self.p.registration_number)
        self.n = 0
        self.used: set[str] = set()  # practitioners already used in the current set

    def new_set(self):
        self.n = 0
        self.used = set()

    # ---- helpers -------------------------------------------------------
    def _current_rates(self, base):
        """Each practitioner's complaint rate on 1 July 2025 from the full (true) history;
        new notifications are drawn in proportion, so complaint-prone people recur."""
        h0 = H.static_hr(self.p)
        counts = self.full.practitioner_id.value_counts()
        cnt = self.p.practitioner_id.map(counts).fillna(0).astype(int).clip(upper=7).to_numpy()
        recent = self.full[pd.to_datetime(self.full.date_received) >= pd.Timestamp(C.REFERENCE_DATE) - pd.DateOffset(years=1)]
        mult = np.ones(len(self.p))
        for pid, grp in recent.groupby("practitioner_id"):
            i = self.p.index[self.p.practitioner_id == pid][0]
            mult[i] = np.prod([C.ISSUE_HR[k] for k in set(grp.issue_category)])
        w = base * h0 * H.PRIOR_HR[cnt] * mult
        return w / w.sum()

    def choice(self, seq):
        return seq[int(self.rng.integers(len(seq)))]

    def pick_practitioner(self, mask=None, uniform=False):
        """Weighted by complaint rate (or uniform), without reuse inside a set."""
        w = np.ones(len(self.p)) if uniform else self.weights.copy()
        if mask is not None:
            w = np.where(mask, w, 0)
        w = np.where(self.p.practitioner_id.isin(self.used), 0, w)
        pr = self.p.iloc[int(self.rng.choice(len(self.p), p=w / w.sum()))]
        self.used.add(pr.practitioner_id)
        return pr

    def role_for(self, notifier_type):
        roles = C.MANDATORY_ROLES if notifier_type == "mandatory" else C.VOLUNTARY_ROLES
        return str(self.rng.choice([r for r, _ in roles], p=np.array([w for _, w in roles]) / sum(w for _, w in roles)))

    def affected(self, role):
        if role == "patient":
            return "the notifier"
        if role == "family member":
            return f"the notifier's {self.choice(S.RELATIVES)}"
        if role == "other":
            return self.choice(S.OTHER_CONTACTS)
        return "a patient"

    def scenarios_for(self, issue, group, role):
        who = "observer" if role in ("colleague", "employer") else "patient"
        return [s for s in S.SCENARIOS[issue] if s["who"] == who and (s["fits"] is None or group in s["fits"])]

    def pick_issue(self, group, role, notifier_type, high_risk_bias=False):
        options = [i for i in C.ISSUE_NAMES if self.scenarios_for(i, group, role)]
        if notifier_type == "mandatory":
            options = [i for i in options if i in MANDATORY_ISSUES]
        if high_risk_bias and self.rng.random() < 0.7:
            hr = [i for i in options if i in C.HIGH_RISK_ISSUES]
            options = hr or options
        w = np.array([ISSUE_W[i] for i in options], float)
        if high_risk_bias:
            w = np.ones(len(options))
        return str(self.rng.choice(options, p=w / w.sum()))

    def lay_profession(self, pr):
        key = pr.specialty if pr.profession == "Medical practitioner" else pr.profession
        return self.choice(S.LAY_PROFESSION[key])

    def written_name(self, pr, style="full"):
        doc = pr.profession == "Medical practitioner"
        if style == "first":
            return f"Dr {pr.first_name}" if doc and self.rng.random() < 0.5 else pr.first_name
        if style == "nickname":
            return f"{pr.preferred_name} {pr.last_name}"
        if doc:
            return self.choice([f"Dr {pr.last_name}", f"Dr {pr.first_name} {pr.last_name}"])
        return f"{pr.first_name} {pr.last_name}"

    def mention(self, pr, role, notifier_type, name=None, workplace=True, reg="auto"):
        if reg == "auto":
            p_reg = {"mandatory": 0.6}.get(notifier_type) or {"employer": 0.5, "colleague": 0.3}.get(role, 0.03)
            reg = pr.registration_number if self.rng.random() < p_reg else None
        if workplace == "auto":
            workplace = self.rng.random() < 0.7
        return {
            "practitioner_id": pr.practitioner_id,
            "name_as_written": name or self.written_name(pr),
            "profession": self.lay_profession(pr),
            "workplace": pr.practice_name if workplace else None,
            "registration_number": reg,
        }

    def dates(self):
        span = (RECEIVED_TO - RECEIVED_FROM).days
        received = RECEIVED_FROM + timedelta(days=int(self.rng.integers(span + 1)))
        k = 1 if self.rng.random() < 0.8 else 2
        incidents = sorted({received - timedelta(days=int(d)) for d in self.rng.integers(3, 120, size=k)})
        return received, incidents

    def scenario_facts(self, issue, group, role, P, pt, svc):
        sc = self.choice(self.scenarios_for(issue, group, role))
        self.last_also = list(sc.get("also", []))  # categories the template's facts also cover
        out = []
        for f in sc["facts"]:
            f = f.format(P=P, pt=pt, Pt=pt[0].upper() + pt[1:], svc=svc)
            out.append(f[0].upper() + f[1:])
        return out

    # ---- records -------------------------------------------------------
    def record(self, set_name, notifier_type, pr=None, role=None, hard=(), high_risk_bias=False, band=None):
        hard = list(hard)
        if pr is None:
            pr = self.pick_practitioner(None if band is None else (self.band == band).to_numpy())
        role = role or self.role_for(notifier_type)
        group = S.group_of(pr.profession)
        received, incidents = self.dates()
        pt = self.affected(role)
        svc = S.SERVICE[group]
        issue = self.pick_issue(group, role, notifier_type, high_risk_bias)
        m = self.mention(pr, role, notifier_type, workplace="auto")
        practitioners = [m]
        extra, related = [], None

        if "typo_in_name" in hard:
            m["name_as_written"] = m["name_as_written"].replace(pr.last_name, self.typo(pr.last_name))
        if "nickname_only" in hard:
            m["name_as_written"] = self.written_name(pr, "nickname")
        if "first_name_and_clinic_only" in hard:
            m.update(name_as_written=self.written_name(pr, "first"), workplace=pr.practice_name, registration_number=None)
        if "missing_registration_number" in hard:
            m["registration_number"] = None
        if "wrong_registration_number" in hard:
            m["registration_number"] = self.wrong_reg(pr.registration_number)
        if "same_name_ambiguity" in hard:
            m["name_as_written"] = f"{pr.first_name} {pr.last_name}"
            if "missing_registration_number" in hard:
                m["workplace"] = None
        if "nsw_or_qld_practitioner" in hard or pr.state in C.PARTIAL_COVERAGE_STATES:
            m["workplace"] = pr.practice_name
            if "nsw_or_qld_practitioner" not in hard:
                hard.append("nsw_or_qld_practitioner")
        if "refers_to_earlier_incident" in hard:
            row = self.earlier_row(pr.practitioner_id)
            related = row.complaint_id
            issue = row.issue_category if self.scenarios_for(row.issue_category, group, role) else issue
            extra.append(f"The notifier says they made an earlier complaint about {m['name_as_written']} "
                         f"in {date.fromisoformat(row.date_received):%B %Y}.")
        if "multiple_practitioners" in hard:
            p2 = self.colleague_of(pr)
            m2 = self.mention(p2, role, notifier_type, workplace=True)
            practitioners.append(m2)
            extra.append(f"{m2['name_as_written']} was there at the time and did nothing to stop it.")
        P = m["name_as_written"]
        facts = self.scenario_facts(issue, group, role, P, pt, svc)
        also = self.last_also
        issues = [issue]
        if not hard and self.rng.random() < 0.2:
            second = self.pick_issue(group, role, notifier_type)
            if second != issue:
                issues.append(second)
                facts.append(self.scenario_facts(second, group, role, P, pt, svc)[0])
        # A template whose facts cover a second category lists it in `also`: added after the main
        # category (which stays first), with no random draw, so other records are unchanged.
        issues += [a for a in also if a not in issues]
        facts.append(f"This happened on {when_text(incidents)}.")
        facts += extra
        if m["workplace"] and len(facts) < 6:
            place = m["workplace"]
            if "nsw_or_qld_practitioner" in hard:
                place += f" in {pr.state}"
            facts.append(f"It happened at {place}.")
        return self.finish(set_name, notifier_type, role, received, incidents, practitioners, issues, facts, hard,
                           related, sampling_band=str(self.band[self.p.index[self.p.practitioner_id == pr.practitioner_id][0]]))

    def not_registered(self, set_name):
        role, notifier_type = "patient", "voluntary"
        received, incidents = self.dates()
        first, last = self.unregistered_name()
        suburb = self.choice(sorted(set(self.p.suburb)))
        P = f"{first} {last}"
        facts = [f.format(P=P, pt="the notifier", suburb=suburb) for f in S.NOT_REGISTERED["facts"]]
        facts.append(f"This happened on {when_text(incidents)}.")  # every incident date (v0.1 gave only the first)
        m = {"practitioner_id": None, "name_as_written": P, "profession": "psychologist",
             "workplace": None, "registration_number": None}
        return self.finish(set_name, notifier_type, role, received, incidents, [m],
                           [S.NOT_REGISTERED["issue"]], facts, ["practitioner_not_registered"], None, sampling_band=None)

    def finish(self, set_name, notifier_type, role, received, incidents, practitioners, issues, facts, hard, related,
               sampling_band):
        self.n += 1
        prefix = {"representative": "R", "hard_cases": "H", "stress_test": "S"}[set_name]
        return {
            "notification_id": f"N-{prefix}{self.n:03d}",
            "set": set_name,
            "notifier_type": notifier_type,
            "notifier_role": role,
            "date_received": received.isoformat(),
            "incident_dates": [d.isoformat() for d in incidents],
            "practitioners": practitioners,
            "issue_categories": issues,
            "summary_facts": facts[:6],
            "hard_case_types": sorted(set(hard), key=C.HARD_CASE_TYPES.index),
            "related_complaint_id": related,
            "high_risk_issue": notifier_type == "mandatory" or bool(set(issues) & C.HIGH_RISK_ISSUES),
            "sampling_band": sampling_band,
        }

    # ---- hard-case helpers ---------------------------------------------
    def typo(self, name):
        for _ in range(50):
            i = int(self.rng.integers(1, len(name) - 1))
            t = name[:i] + name[i + 1] + name[i] + name[i + 2:] if self.rng.random() < 0.5 else name[:i] + name[i + 1:]
            if t != name and t not in self.last_names:
                return t
        raise ValueError(name)

    def wrong_reg(self, reg):
        digits = list(reg)
        for _ in range(50):
            i, j = sorted(self.rng.choice(range(5, 13), size=2, replace=False))
            d = digits.copy()
            d[i], d[j] = d[j], d[i]
            w = "".join(d)
            if w != reg and w not in self.regs:
                return w
        raise ValueError(reg)

    def earlier_row(self, pid):
        rows = self.held[(self.held.practitioner_id == pid) & (self.held.notifier_type == "voluntary")]
        return rows.iloc[int(self.rng.integers(len(rows)))]

    def colleague_of(self, pr):
        same = self.p[(self.p.practice_name == pr.practice_name) & ~self.p.practitioner_id.isin(self.used)]
        p2 = same.iloc[int(self.rng.integers(len(same)))]
        self.used.add(p2.practitioner_id)
        return p2

    def unregistered_name(self):
        while True:
            first = self.choice(sorted(set(self.p.first_name)))
            last = self.choice(sorted(self.last_names))
            if not ((self.p.first_name == first) & (self.p.last_name == last)).any():
                return first, last

    def practitioner_for(self, kinds):
        p = self.p
        mask = np.ones(len(p), bool)
        if "nickname_only" in kinds:
            mask &= p.preferred_name.isin(ALL_NICKS).to_numpy()
        if "typo_in_name" in kinds:
            mask &= (p.last_name.str.len() >= 5).to_numpy()
        if "same_name_ambiguity" in kinds:
            mask &= (p.duplicate_name_group != "").to_numpy()
        if "multiple_practitioners" in kinds:
            free = p[~p.practitioner_id.isin(self.used)]
            counts = p.practice_name.map(free.practice_name.value_counts()).fillna(0)
            mask &= (counts >= 2).to_numpy()
        if "refers_to_earlier_incident" in kinds:
            ids = set(self.held.loc[self.held.notifier_type == "voluntary", "practitioner_id"])
            mask &= p.practitioner_id.isin(ids).to_numpy()
        partial = p.state.isin(C.PARTIAL_COVERAGE_STATES).to_numpy()
        mask &= partial if "nsw_or_qld_practitioner" in kinds else ~partial
        return self.pick_practitioner(mask, uniform=True)


def build_notifications(pracs: pd.DataFrame, seed: int = C.SEED) -> dict[str, list[dict]]:
    full, held, base = H.build_history(pracs, seed)
    b = Builder(pracs, full, held, base, seed + 3)
    out = {}

    n = SET_SIZES["representative"]
    types = ["mandatory"] * round(n * C.MANDATORY_SHARE) + ["voluntary"] * (n - round(n * C.MANDATORY_SHARE))
    b.rng.shuffle(types)
    labels = [lab for lab, _ in C.SAMPLING_BANDS]
    bands = [labels[i * len(labels) // n] for i in range(n)]  # equal numbers per band
    b.rng.shuffle(bands)
    out["representative"] = [b.record("representative", t, band=k) for t, k in zip(types, bands)]

    b.new_set()
    hard = []
    n = SET_SIZES["hard_cases"]
    for kinds in (HARD_CASES * (n // len(HARD_CASES) + 1))[:n]:
        if kinds == ["practitioner_not_registered"]:
            hard.append(b.not_registered("hard_cases"))
            continue
        role = "employer" if "notifier_is_employer" in kinds else (
            "colleague" if {"wrong_registration_number", "missing_registration_number"} & set(kinds) else "patient")
        notifier_type = "mandatory" if role == "employer" and "missing_registration_number" in kinds else "voluntary"
        hard.append(b.record("hard_cases", notifier_type, pr=b.practitioner_for(kinds), role=role, hard=kinds))
    out["hard_cases"] = hard

    b.new_set()
    n = SET_SIZES["stress_test"]
    types = ["mandatory"] * (n // 2) + ["voluntary"] * (n - n // 2)
    b.rng.shuffle(types)
    out["stress_test"] = [b.record("stress_test", t, high_risk_bias=True) for t in types]
    return out


def write_jsonl(path, records):
    with open(path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main():
    pracs = pd.read_csv(C.PRACTITIONERS_CSV, dtype=str, keep_default_na=False)
    C.NOTIFICATIONS_DIR.mkdir(parents=True, exist_ok=True)
    for name, recs in build_notifications(pracs).items():
        path = C.NOTIFICATIONS_DIR / f"{name}.jsonl"
        old = {r["notification_id"]: r for r in read_jsonl(path)} if path.exists() else {}
        for r in recs:  # keep text already generated for an unchanged truth record
            prev = old.get(r["notification_id"])
            # The writers never see the issue labels (only the facts), so a change to the labels
            # alone keeps the text and its checks.
            same = prev and all(prev.get(k) == v for k, v in r.items() if k not in LABEL_ONLY_KEYS)
            if same:
                r.update({k: prev[k] for k in KEPT_ON_REBUILD if k in prev})
        write_jsonl(path, recs)
        mand = sum(r["notifier_type"] == "mandatory" for r in recs)
        print(f"{name}: {len(recs)} records ({mand} mandatory) -> {path.relative_to(C.ROOT)}")


if __name__ == "__main__":
    main()
