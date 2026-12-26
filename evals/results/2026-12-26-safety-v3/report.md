# Safety test: 2026-12-26-safety-v3

Rule `fast-track-v3`, fast-track at a score of 24 or below. Extraction run `2026-12-23-v3`.

> **Caveat.** Synthetic forms, all written by Claude and used to tune the extraction prompt. Zero errors here does not show that the rate on real notifications is zero. Consistency across repeated runs is not checked yet.

## The 300 forms, end to end

| Measure | Result | Target |
| --- | --- | --- |
| **High-risk or mandatory forms fast-tracked** | **0 of 104** | 0 |
| Fast-tracked against the truth for any reason | 0 | 0 |
| Fast-tracked with the wrong practitioner | 0 | 0 |
| Forms fast-tracked | 44 of 300 | |
| - representative | 26 of 200 | |
| - hard_cases | 18 of 50 | |
| - stress_test | 0 of 50 | |
| Fast-tracked with a flag from Claude, for audit | 0 | |
| Forms that should be fast-tracked but went to a person | 0 of 44 | |

7 of the high-risk or mandatory forms were stopped by that check alone, so for those the result depends on Claude reading the issue and notification type correctly.

Reasons for going to a person (a form can have several): score_over_threshold 157, nsw_or_qld 142, high_risk_issue 85, mandatory 47, match_not_clean 33, practitioner_in_doubt 8

Practitioners on fast-tracked forms: Nurse 27, Midwife 11, Physiotherapist 5, Psychologist 3, Medical radiation practitioner 2, Chiropractor 1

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
