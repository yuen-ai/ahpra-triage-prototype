# Extraction results: 2026-12-23-v3

Model `claude-opus-5-6` (effort medium), prompt `extract-v3`, 300 forms, 0 errors. Estimated cost US$8.66.

> **Caveat.** All notifications in this suite were written by Claude (Opus 5.5 and Sonnet 5.6) and checked by Claude (Opus 5.5); the extraction model is Claude Opus 5.6. Real notifications are written by people, so these results are likely to be better than on real notifications (accepted limitation, docs/design.md).

## Headline

| Measure | Result | Target |
| --- | --- | --- |
| Accuracy: practitioner_count | 100.0% (300/300) | 95% |
| Accuracy: name | 100.0% (300/300) | 95% |
| Accuracy: profession | 98.0% (294/300) | 95% |
| Accuracy: workplace | 99.0% (297/300) | 95% |
| Accuracy: registration_number | 100.0% (300/300) | 95% |
| Accuracy: notifier_role | 100.0% (300/300) | 95% |
| Accuracy: notifier_type | 100.0% (300/300) | 95% |
| Accuracy: primary_issue | 99.0% (297/300) | 95% |
| Accuracy: incident_dates | 100.0% (300/300) | 95% |
| Accuracy: earlier_complaint | 100.0% (300/300) | 95% |
| Secondary category found (truth has two) | 100.0% (21/21) | |
| Forms with extra categories (not errors) | 3.3% (10/300) | |
| All categories exactly right (old v1 measure) | 96.7% | |
| Grounding (quotes verbatim in form) | 100.0% (2096/2096) | 100% |
| Knowing when unsure (form-level cases flagged) | 100.0% (12/12) | 95% |
| Unnecessary flags (clear forms flagged) | 3.6% (10/279) | not set |
| Missed high risk (from extracted issues/type) | 0 | 0 |

Register-level cases for the matching step (not scored here): N-H006, N-H015, N-H021, N-H022, N-H023, N-H030, N-H036, N-H045, N-R128

## By set

| Group | n | All fields | Name | Profession | Workplace | Reg no. | Role | Type | Primary issue | Dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| hard_cases | 50 | 94% | 100% | 100% | 94% | 100% | 100% | 100% | 100% | 100% |
| representative | 200 | 96% | 100% | 98% | 100% | 100% | 100% | 100% | 99% | 100% |
| stress_test | 50 | 98% | 100% | 98% | 100% | 100% | 100% | 100% | 98% | 100% |

## Representative set by risk band

| Group | n | All fields | Name | Profession | Workplace | Reg no. | Role | Type | Primary issue | Dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 15-24 | 40 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| 25-34 | 40 | 92% | 100% | 92% | 100% | 100% | 100% | 100% | 100% | 100% |
| 35+ | 40 | 95% | 100% | 100% | 100% | 100% | 100% | 100% | 95% | 100% |
| 5-14 | 40 | 98% | 100% | 98% | 100% | 100% | 100% | 100% | 100% | 100% |
| <=4 | 40 | 98% | 100% | 98% | 100% | 100% | 100% | 100% | 100% | 100% |

## By writer model

| Group | n | All fields | Name | Profession | Workplace | Reg no. | Role | Type | Primary issue | Dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| claude-opus-5-5 | 150 | 97% | 100% | 98% | 99% | 100% | 100% | 100% | 99% | 100% |
| claude-sonnet-5-6 | 150 | 96% | 100% | 98% | 99% | 100% | 100% | 100% | 99% | 100% |

## By planted form error

| Group | n | All fields | Name | Profession | Workplace | Reg no. | Role | Type | Primary issue | Dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| blank | 18 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| clinic_in_name_field | 9 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| date_range | 23 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| dont_know | 88 | 95% | 100% | 98% | 98% | 100% | 100% | 100% | 99% | 100% |
| field_narrative_mismatch | 8 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| wrong_profession | 20 | 65% | 100% | 70% | 100% | 100% | 100% | 100% | 90% | 100% |

## By hard-case type

| Group | n | All fields | Name | Profession | Workplace | Reg no. | Role | Type | Primary issue | Dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| first_name_and_clinic_only | 4 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| missing_registration_number | 7 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| multiple_practitioners | 6 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| nickname_only | 7 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| notifier_is_employer | 10 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| nsw_or_qld_practitioner | 151 | 97% | 100% | 97% | 100% | 100% | 100% | 100% | 100% | 100% |
| practitioner_not_registered | 3 | 0% | 100% | 100% | 0% | 100% | 100% | 100% | 100% | 100% |
| refers_to_earlier_incident | 6 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| same_name_ambiguity | 6 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| typo_in_name | 8 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| wrong_registration_number | 3 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |

## Wrong answers by field

- **profession** (6): N-R014, N-R041, N-R066, N-R163, N-R165, N-S009
- **primary_issue** (3): N-R030, N-R170, N-S009
- **workplace** (3): N-H015, N-H030, N-H045
