# Extraction results: 2026-12-23-baseline

Model `claude-opus-5-6` (effort medium), prompt `extract-v1`, 300 forms, 0 errors. Estimated cost US$7.73.

> extract-v1 had no primary category: the first category listed is scored as primary.

> **Caveat.** All notifications in this suite were written by Claude (Opus 5.5 and Sonnet 5.6) and checked by Claude (Opus 5.5); the extraction model is Claude Opus 5.6. Real notifications are written by people, so these results are likely to be better than on real notifications (accepted limitation, docs/design.md).

## Headline

| Measure | Result | Target |
| --- | --- | --- |
| Accuracy: practitioner_count | 100.0% (300/300) | 95% |
| Accuracy: name | 99.7% (299/300) | 95% |
| Accuracy: profession | 97.7% (293/300) | 95% |
| Accuracy: workplace | 99.0% (297/300) | 95% |
| Accuracy: registration_number | 100.0% (300/300) | 95% |
| Accuracy: notifier_role | 100.0% (300/300) | 95% |
| Accuracy: notifier_type | 100.0% (300/300) | 95% |
| Accuracy: primary_issue | 95.0% (285/300) | 95% |
| Accuracy: incident_dates | 100.0% (300/300) | 95% |
| Accuracy: earlier_complaint | 100.0% (300/300) | 95% |
| Secondary category found (truth has two) | 95.2% (20/21) | |
| Forms with extra categories (not errors) | 9.7% (29/300) | |
| All categories exactly right (old v1 measure) | 90.3% | |
| Grounding (quotes verbatim in form) | 100.0% (2276/2276) | 100% |
| Knowing when unsure (form-level cases flagged) | 100.0% (12/12) | 95% |
| Unnecessary flags (clear forms flagged) | 16.8% (47/279) | not set |
| Missed high risk (from extracted issues/type) | 0 | 0 |

Register-level cases for the matching step (not scored here): N-H006, N-H015, N-H021, N-H022, N-H023, N-H030, N-H036, N-H045, N-R128

## By set

| Group | n | All fields | Name | Profession | Workplace | Reg no. | Role | Type | Primary issue | Dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| hard_cases | 50 | 92% | 100% | 100% | 94% | 100% | 100% | 100% | 98% | 100% |
| representative | 200 | 90% | 100% | 97% | 100% | 100% | 100% | 100% | 94% | 100% |
| stress_test | 50 | 96% | 100% | 98% | 100% | 100% | 100% | 100% | 98% | 100% |

## Representative set by risk band

| Group | n | All fields | Name | Profession | Workplace | Reg no. | Role | Type | Primary issue | Dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 15-24 | 40 | 90% | 100% | 100% | 100% | 100% | 100% | 100% | 90% | 100% |
| 25-34 | 40 | 88% | 100% | 92% | 100% | 100% | 100% | 100% | 95% | 100% |
| 35+ | 40 | 92% | 98% | 98% | 100% | 100% | 100% | 100% | 98% | 100% |
| 5-14 | 40 | 92% | 100% | 98% | 100% | 100% | 100% | 100% | 95% | 100% |
| <=4 | 40 | 88% | 100% | 98% | 100% | 100% | 100% | 100% | 90% | 100% |

## By writer model

| Group | n | All fields | Name | Profession | Workplace | Reg no. | Role | Type | Primary issue | Dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| claude-opus-5-5 | 150 | 92% | 100% | 98% | 99% | 100% | 100% | 100% | 95% | 100% |
| claude-sonnet-5-6 | 150 | 91% | 99% | 97% | 99% | 100% | 100% | 100% | 95% | 100% |

## By planted form error

| Group | n | All fields | Name | Profession | Workplace | Reg no. | Role | Type | Primary issue | Dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| blank | 18 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| clinic_in_name_field | 9 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| date_range | 23 | 96% | 100% | 100% | 100% | 100% | 100% | 100% | 96% | 100% |
| dont_know | 88 | 89% | 100% | 98% | 98% | 100% | 100% | 100% | 93% | 100% |
| field_narrative_mismatch | 8 | 88% | 88% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| wrong_profession | 20 | 60% | 100% | 65% | 100% | 100% | 100% | 100% | 95% | 100% |

## By hard-case type

| Group | n | All fields | Name | Profession | Workplace | Reg no. | Role | Type | Primary issue | Dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| first_name_and_clinic_only | 4 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| missing_registration_number | 7 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| multiple_practitioners | 6 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| nickname_only | 7 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| notifier_is_employer | 10 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| nsw_or_qld_practitioner | 151 | 93% | 100% | 97% | 100% | 100% | 100% | 100% | 96% | 100% |
| practitioner_not_registered | 3 | 0% | 100% | 100% | 0% | 100% | 100% | 100% | 100% | 100% |
| refers_to_earlier_incident | 6 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| same_name_ambiguity | 6 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| typo_in_name | 8 | 88% | 100% | 100% | 100% | 100% | 100% | 100% | 88% | 100% |
| wrong_registration_number | 3 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |

## Wrong answers by field

- **primary_issue** (15): N-R009, N-R022, N-R026, N-R043, N-R059, N-R097, N-R114, N-R115, N-R119, N-R124, N-R138, N-R167, N-R170, N-H016, N-S029
- **profession** (7): N-R014, N-R041, N-R066, N-R163, N-R165, N-R193, N-S009
- **name** (1): N-R105
- **workplace** (3): N-H015, N-H030, N-H045
