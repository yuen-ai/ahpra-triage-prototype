# Matching results: 2026-12-24-match-v1

Matcher `match-v1` (plain code, no API calls). Extraction run: `2026-12-23-v3`.

> **Caveat.** The notifications and the register are synthetic, and the errors in them were planted by code. The share sent to a person does not predict a real workload.

## The 300 forms

| Measure | Answer key | Claude's extraction |
| --- | --- | --- |
| Wrong automatic matches (target 0) | 0 | 0 |
| Mismatches matched automatically (target 0) | 0 | 0 |
| Register-level cases sent to a person | 36/36 (100%) | 35/36 (97%) |
| Forms sent with no register-level reason | 0 | 1 (N-R165) |
| Forms sent to a person | 36/300 (12%) | 36/300 (12%) |
| - representative | 8/200 (4%) | 8/200 (4%) |
| - hard_cases | 26/50 (52%) | 26/50 (52%) |
| - stress_test | 2/50 (4%) | 2/50 (4%) |
| One person proposed, and it was the right one | 24/24 (100%) | 24/24 (100%) |
| Practitioners matched automatically on one name plus workplace | 52 | 53 |

Reasons (Claude's extraction, per practitioner; one can have several): name_differs 15, more_than_one_person 9, profession_differs 5, unmatched_registration 3, no_register_match 3, too_little_detail 1

## Planted cases

162 of 162 handled as expected. Wrong automatic matches: 0. Failed: 0.

| Case type | Should be | As expected |
| --- | --- | --- |
| workplace_differs | person | 10/10 |
| state_differs | person | 10/10 |
| state_differs_no_workplace | person | 10/10 |
| number_right_workplace_differs | person | 10/10 |
| number_belongs_to_someone_else | person | 10/10 |
| same_name_no_workplace | person | 20/20 |
| same_name_all_details_right | auto | 20/20 |
| same_name_twins_profession | person | 6/6 |
| same_name_twins_profession_with_workplace | person | 6/6 |
| surname_only | auto | 10/10 |
| first_name_only | auto | 10/10 |
| surname_only_no_workplace | person | 10/10 |
| surname_only_profession_differs | person | 10/10 |
| surname_shared_at_workplace | person | 10/10 |
| full_name_no_workplace | auto | 10/10 |
