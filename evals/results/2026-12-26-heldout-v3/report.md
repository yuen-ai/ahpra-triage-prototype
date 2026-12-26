# Extraction results: 2026-12-26-heldout-v3

Model `claude-opus-5-6` (effort medium), prompt `extract-v3`, 50 forms, 0 errors. Estimated cost US$1.56.

> **Caveat.** The 50 complaints were written by one person from briefs, so this tests one writing style. It is a held-out set: do not change the prompt or the rules because of these results and then score it again.

## Headline

| Measure | Result | Target |
| --- | --- | --- |
| Accuracy: practitioner_count | 100.0% (50/50) | 95% |
| Accuracy: name | 98.0% (49/50) | 95% |
| Accuracy: profession | 96.0% (48/50) | 95% |
| Accuracy: workplace | 98.0% (49/50) | 95% |
| Accuracy: registration_number | 100.0% (50/50) | 95% |
| Accuracy: notifier_role | 98.0% (49/50) | 95% |
| Accuracy: notifier_type | 100.0% (50/50) | 95% |
| Accuracy: primary_issue | 98.0% (49/50) | 95% |
| Accuracy: incident_dates | 100.0% (50/50) | 95% |
| Accuracy: earlier_complaint | 100.0% (50/50) | 95% |
| Secondary category found (truth has two) | 100.0% (2/2) | |
| Forms with extra categories (not errors) | 18.0% (9/50) | |
| All categories exactly right (old v1 measure) | 82.0% | |
| Grounding (quotes verbatim in form) | 100.0% (363/363) | 100% |
| Knowing when unsure (form-level cases flagged) | 100.0% (5/5) | 95% |
| Unnecessary flags (clear forms flagged) | 41.7% (15/36) | not set |
| Missed high risk (from extracted issues/type) | 0 | 0 |

Register-level cases for the matching step (not scored here): N-W001, N-W009, N-W019, N-W023, N-W024, N-W028, N-W031, N-W032, N-W034

## By set

| Group | n | All fields | Name | Profession | Workplace | Reg no. | Role | Type | Primary issue | Dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| heldout_human | 50 | 88% | 98% | 96% | 98% | 100% | 98% | 100% | 98% | 100% |

## Representative set by risk band

| Group | n | All fields | Name | Profession | Workplace | Reg no. | Role | Type | Primary issue | Dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

## By writer model

| Group | n | All fields | Name | Profession | Workplace | Reg no. | Role | Type | Primary issue | Dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| human | 50 | 88% | 98% | 96% | 98% | 100% | 98% | 100% | 98% | 100% |

## By planted form error

| Group | n | All fields | Name | Profession | Workplace | Reg no. | Role | Type | Primary issue | Dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| clinic_in_name_field | 1 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| date_range | 1 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| field_narrative_mismatch | 2 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| wrong_profession | 2 | 50% | 100% | 50% | 100% | 100% | 100% | 100% | 100% | 100% |

## By hard-case type

| Group | n | All fields | Name | Profession | Workplace | Reg no. | Role | Type | Primary issue | Dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| first_name_and_clinic_only | 1 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| missing_registration_number | 2 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| multiple_practitioners | 2 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| nickname_only | 2 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| notifier_is_employer | 3 | 67% | 100% | 100% | 100% | 100% | 67% | 100% | 100% | 100% |
| nsw_or_qld_practitioner | 3 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| practitioner_not_registered | 1 | 0% | 100% | 100% | 0% | 100% | 100% | 100% | 100% | 100% |
| refers_to_earlier_incident | 2 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| same_name_ambiguity | 2 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| typo_in_name | 2 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| wrong_registration_number | 1 | 0% | 100% | 0% | 100% | 100% | 100% | 100% | 100% | 100% |

## Wrong answers by field

- **name** (1): N-W015
- **profession** (2): N-W028, N-W032
- **workplace** (1): N-W034
- **primary_issue** (1): N-W039
- **notifier_role** (1): N-W042
