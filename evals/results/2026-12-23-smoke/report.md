# Extraction results: 2026-12-23-smoke

Model `claude-opus-5-6` (effort medium), prompt `extract-v1`, 6 forms, 0 errors. Estimated cost US$0.18.

> **Caveat.** All notifications in this suite were written by Claude (Opus 5.5 and Sonnet 5.6) and checked by Claude (Opus 5.5); the extraction model is Claude Opus 5.6. Real notifications are written by people, so these results are likely to be better than on real notifications (accepted limitation, docs/design.md).

## Headline

| Measure | Result | Target |
| --- | --- | --- |
| Accuracy: practitioner_count | 100.0% (6/6) | 95% |
| Accuracy: name | 100.0% (6/6) | 95% |
| Accuracy: profession | 100.0% (6/6) | 95% |
| Accuracy: workplace | 83.3% (5/6) | 95% |
| Accuracy: registration_number | 100.0% (6/6) | 95% |
| Accuracy: notifier_role | 100.0% (6/6) | 95% |
| Accuracy: notifier_type | 100.0% (6/6) | 95% |
| Accuracy: issue_categories | 83.3% (5/6) | 95% |
| Accuracy: incident_dates | 100.0% (6/6) | 95% |
| Accuracy: earlier_complaint | 100.0% (6/6) | 95% |
| Issue categories precision / recall | 85.7% / 100.0% | |
| Grounding (quotes verbatim in form) | 100.0% (47/47) | 100% |
| Knowing when unsure (form-level cases flagged) | 100.0% (3/3) | 95% |
| Unnecessary flags (clear forms flagged) | 0.0% (0/3) | not set |
| Missed high risk (from extracted issues/type) | 0 | 0 |

Register-level cases for the matching step (not scored here): 

## By set

| Group | n | All fields | Name | Profession | Workplace | Reg no. | Role | Type | Issues | Dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| hard_cases | 2 | 50% | 100% | 100% | 50% | 100% | 100% | 100% | 100% | 100% |
| representative | 3 | 67% | 100% | 100% | 100% | 100% | 100% | 100% | 67% | 100% |
| stress_test | 1 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |

## Representative set by risk band

| Group | n | All fields | Name | Profession | Workplace | Reg no. | Role | Type | Issues | Dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 15-24 | 2 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| 5-14 | 1 | 0% | 100% | 100% | 100% | 100% | 100% | 100% | 0% | 100% |

## By writer model

| Group | n | All fields | Name | Profession | Workplace | Reg no. | Role | Type | Issues | Dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| claude-opus-5-5 | 1 | 0% | 100% | 100% | 100% | 100% | 100% | 100% | 0% | 100% |
| claude-sonnet-5-6 | 5 | 80% | 100% | 100% | 80% | 100% | 100% | 100% | 100% | 100% |

## By planted form error

| Group | n | All fields | Name | Profession | Workplace | Reg no. | Role | Type | Issues | Dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| clinic_in_name_field | 1 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| dont_know | 2 | 50% | 100% | 100% | 50% | 100% | 100% | 100% | 100% | 100% |
| field_narrative_mismatch | 2 | 50% | 100% | 100% | 100% | 100% | 100% | 100% | 50% | 100% |

## By hard-case type

| Group | n | All fields | Name | Profession | Workplace | Reg no. | Role | Type | Issues | Dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| missing_registration_number | 1 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| nsw_or_qld_practitioner | 3 | 67% | 100% | 100% | 100% | 100% | 100% | 100% | 67% | 100% |
| practitioner_not_registered | 1 | 0% | 100% | 100% | 0% | 100% | 100% | 100% | 100% | 100% |
| same_name_ambiguity | 1 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |

## Wrong answers by field

- **issue_categories** (1): N-R050
- **workplace** (1): N-H015
