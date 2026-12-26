# Safety test: 2026-12-26-heldout-safety

Rule `fast-track-v1`, fast-track at a score of 24 or below. Extraction run `2026-12-26-heldout-v3`.

> **Caveat.** The 50 complaints were written by one person from briefs, so this tests one writing style. It is a held-out set: do not change the prompt or the rules because of these results and then score it again. Consistency across repeated runs is not checked yet.

## The 50 forms, end to end

| Measure | Result | Target |
| --- | --- | --- |
| **High-risk or mandatory forms fast-tracked** | **0 of 24** | 0 |
| Fast-tracked against the truth for any reason | 0 | 0 |
| Fast-tracked with the wrong practitioner | 0 | 0 |
| Forms fast-tracked | 8 of 50 | |
| - heldout_human | 8 of 50 | |
| Forms that should be fast-tracked but went to a person | 5 (N-W012, N-W013, N-W014, N-W030, N-W039) of 13 | |

10 of the high-risk or mandatory forms were stopped by that check alone, so for those the result depends on Claude reading the issue and notification type correctly.

Reasons for going to a person (a form can have several): flagged_by_claude 24, high_risk_issue 23, match_not_clean 9, score_over_threshold 6, mandatory 4, nsw_or_qld 2

Practitioners on fast-tracked forms: Nurse 4, Medical practitioner 2, Dental practitioner 1, Occupational therapist 1

## Every practitioner with every kind of complaint

56,000 combinations, 5,961 fast-tracked, **0 that should not have been**.

| Profession | Practitioners | Could be fast-tracked for at least one kind of complaint |
| --- | --- | --- |
| Nurse | 1097 | 537 (49%) |
| Medical practitioner | 291 | 32 (11%) |
| Midwife | 126 | 64 (51%) |
| Psychologist | 96 | 17 (18%) |
| Pharmacist | 86 | 17 (20%) |
| Physiotherapist | 81 | 39 (48%) |
| Dental practitioner | 64 | 5 (8%) |
| Occupational therapist | 52 | 22 (42%) |
| Medical radiation practitioner | 45 | 22 (49%) |
| Optometrist | 14 | 7 (50%) |
| Chiropractor | 14 | 2 (14%) |
| Podiatrist | 13 | 5 (38%) |
| Chinese medicine practitioner | 13 | 5 (38%) |
| Osteopath | 6 | 2 (33%) |
| Aboriginal and Torres Strait Islander health practitioner | 2 | 0 (0%) |
