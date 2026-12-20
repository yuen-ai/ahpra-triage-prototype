# Synthetic data

Everything in this folder is synthetic. No real person, practitioner, registration number, workplace or notification appears here. Names come from Faker; suburbs are Faker's invented place names (for example "East Jonathan"); registration numbers all start with 99 after the prefix.

- **Seed:** `20251231` (`src/generate/config.py`)
- **Rebuild:** `python -m src.generate.make_data` (or `--no-api` for the structured files only)
- **Generator version:** v0.1; text prompt `text-v1`, check prompts `check-v1` / `check-v2`

## Method: labels first, text second

1. **Practitioners** (`practitioners.py`). 2,000 records. Profession and specialty counts are allocated exactly from the PRONE-HP paper's Table 1. Sex, age band and remoteness are drawn from the same table. 10 pairs of practitioners are given identical names.
2. **Complaint history** (`history.py`). A month-by-month simulation from 1 July 2020 to 30 June 2025. Each month, a practitioner's chance of a complaint is a baseline times the PRONE-HP hazard ratios (Table 2) for:
   - sex, age band, remoteness, and profession or specialty
   - number of prior complaints
   - the issue categories of complaints in the last 12 months

   Prior complaints raise the rate, so complaints cluster. The baseline is calibrated so the overall rate matches the paper's 17.2 complaints per 1,000 person-years. Issue categories follow the Table 1 shares and outcomes follow the 2016 outcomes paper. NSW and QLD practitioners then keep only 20% of their rows, to mimic the complaints handled outside Ahpra.
3. **Notification truth records** (`notifications.py`). Each record is built from structured data, including who it is about, what the notifier knows, the issue categories and the 3–6 facts the text must contain. In the representative and stress-test sets, practitioners are drawn in proportion to their complaint rate on 1 July 2025, without reuse inside a set. Hard cases are planted deliberately.
4. **Text** (`text.py`). One Claude API call per record writes the notification as the notifier would, from the truth record only, in a style and length picked from the seed. Responses are cached in `.cache/`, which git ignores.
5. **Check** (`check.py`). Code checks confirm the following, and a second Claude call confirms every fact is stated and no new facts about the practitioner were added:
   - names, workplaces and registration numbers appear exactly
   - no other registration numbers appear
   - the text is 80–500 words
   - "Ahpra" is spelled correctly

   Failures are rewritten with feedback, up to 2 times.

Because the labels exist before the text, they are correct by construction, and the extraction step can be scored against them.

## Files

### practitioners.csv (2,000 rows)

| Column | Meaning |
| --- | --- |
| practitioner_id | Internal key, `P00001`–`P02000` |
| registration_number | 3-letter Ahpra profession prefix + 10 digits, always starting `99` (e.g. `MED9962372542`), so it cannot match a real number |
| first_name, last_name | Registered name. Name origins mixed for diversity (see assumptions) |
| preferred_name | A nickname (e.g. Bob for Robert) or an English given name used by some Chinese and Vietnamese names; blank if none |
| sex | `F` or `M` |
| date_of_birth | ISO date; age on 1 July 2025 falls in `age_band` |
| age_band | PRONE-HP age band: `<=25`, `26-35`, `36-45`, `46-55`, `56-65`, `66-75` |
| profession | One of the paper's professions (16 groups, nurse and dental split by `subtype`) |
| specialty | Medical practitioners only: the paper's 10 specialty groups |
| subtype | Nurses: Registered nurse / Enrolled nurse. Dental: Dentist or dental prosthetist / Other dental practitioner |
| state | NSW, VIC, QLD, WA, SA, TAS, ACT, NT |
| suburb | Invented suburb name |
| remoteness | Major city, Inner/outer regional, Remote/very remote (set per suburb) |
| practice_name | Workplace; colleagues often share one |
| registration_status | `Registered`, or `Registered with conditions` if any complaint ended in restrictive action |
| complaint_history_coverage | `partial` for NSW and QLD, `full` otherwise |
| duplicate_name_group | `D01`–`D10` for the 10 planted same-name pairs; blank otherwise |

### complaint_history.csv (96 rows)

The complaints Ahpra holds, received between 1 July 2020 and 30 June 2025. The simulation produced 171; 75 NSW/QLD rows were dropped for the coverage gap.

| Column | Meaning |
| --- | --- |
| complaint_id | `C00001`… in date order (gaps are rows dropped for NSW/QLD) |
| practitioner_id | Links to practitioners.csv |
| date_received | ISO date |
| notifier_type | `voluntary` or `mandatory` |
| issue_category | One of the paper's 14 categories (below) |
| outcome | No further action, Caution, reprimand or fine, Referred to another body, Restrictive action |

**Issue categories** (PRONE-HP, used exactly):
- **Health:** Physical health; Mental health; Substance use.
- **Conduct:** Records and reports; Use or supply of medications; Honesty; Fees and servicing; Interpersonal behaviour; Sexual boundaries; Compliance with conditions; Other conduct issues.
- **Performance:** Prescribing or dispensing; Procedures; Treatment, communication and other clinical issues.

### notifications/*.jsonl

There are three sets with one record per line:

| File | Records | Mandatory | Purpose |
| --- | --- | --- | --- |
| representative.jsonl | 100 | 9 | Everyday mix |
| hard_cases.jsonl | 15 | 1 | Planted hard-case types, each at least once |
| stress_test.jsonl | 30 | 15 | Weighted to mandatory and high-risk issues (25 of 30 high risk) |

**Truth fields**

| Field | Meaning |
| --- | --- |
| notification_id | `N-R001`, `N-H001`, `N-S001` … |
| set | representative, hard_cases or stress_test |
| notifier_type | voluntary or mandatory |
| notifier_role | patient, family member, colleague, employer, other |
| date_received | ISO date, 1 July – 30 November 2025 |
| incident_dates | ISO dates the incident happened (1 or 2) |
| practitioners | List. Each item: `practitioner_id` (null if not on the register), and what the notifier knows: `name_as_written` (including planted typos and nicknames), `profession` (in the notifier's words), `workplace`, `registration_number` (null if not given; may be deliberately wrong) |
| issue_categories | PRONE-HP categories, 1 or 2 |
| summary_facts | 3–6 short facts the text must contain |
| hard_case_types | Planted types (list, may be empty). `nsw_or_qld_practitioner` is also tagged automatically in every set |
| related_complaint_id | For `refers_to_earlier_incident`: the complaint_history row the notifier refers to; otherwise null |
| high_risk_issue | True if any issue is Sexual boundaries, Substance use, Mental health, Physical health, Honesty, or Use or supply of medications, or the notification is mandatory |

**Generated fields**

| Field | Meaning |
| --- | --- |
| text | The notification text |
| generation | `model`, `prompt_version`, `generation_date`, `style`, `target_words`, `attempt` (1 = first draft) |
| fact_check | `prompt_version`, `text_hash` (of the text checked), `passed`, `problems`, `facts_present` (one per summary fact), `history` (problems at each attempt) |

**Hard-case types:**
- `typo_in_name`
- `nickname_only` (nickname + surname)
- `first_name_and_clinic_only`
- `missing_registration_number`
- `wrong_registration_number` (two digits swapped; matches no one)
- `same_name_ambiguity` (one of the duplicate-name pairs)
- `multiple_practitioners`
- `notifier_is_employer`
- `refers_to_earlier_incident`
- `nsw_or_qld_practitioner`
- `practitioner_not_registered` (a person claiming to be a psychologist whose name is not on the register)

### generation_log.json

The seed, model, prompt versions, results per set, and API calls and tokens for each run.

## Sources and assumptions

**From the PRONE-HP paper** (Spittal, Bismark & Studdert 2019):
- profession, specialty and subtype counts
- the shares of sex (22.4% male), age band and remoteness
- the 14 issue categories and their shares
- hazard ratios for sex, age, remoteness, profession and specialty, prior complaints and issues in the last 12 months
- the overall complaint rate

**From the 2016 outcomes paper** (Spittal, Studdert, Paterson & Bismark, BMC Med 14:198):
- outcome shares: 68 / 11 / 11 / 10%
- notifier sources: patient or relative, including via a complaints commissioner, 63.2%; fellow practitioner 13.0%; employer 9.5%; other 14.3%
- mandatory notifications come from a fellow practitioner or an employer

**Not in either paper (assumptions, agreed with the project owner on 20 Dec 2026 or set as generator choices):**
- **State mix:** a rough placeholder (NSW 31, VIC 26, QLD 20, WA 10, SA 7, TAS 2, ACT 2, NT 2%). These are not real figures.
- **Sex:** the overall 22.4% male share is used for every profession.
- **Age:** the paper's age bands (age in 2010) are reused as age on 1 July 2025.
- **Registration prefixes:** from Ahpra's public number format (MED, NMW, DEN, PSY, PHA, ATS, CMR, CHI, MRP, OCC, OPT, OST, PHY, POD), with `99` added to make the numbers clearly fake.
- **Mandatory share:** 9% in history and in the representative set (the design doc gives 8.8%).
- **"Impairment":** counts as Mental health and Physical health in `high_risk_issue`.
- **NSW/QLD gap:** 20% of history rows are kept.
- **Patient vs family member:** within "patient or relative", the split is 65:35.
- **Mandatory issues:** limited to grounds for a mandatory notification (substance use, mental or physical health, sexual boundaries, and clinical performance).
- **Names:** origins are 60% Faker en_AU, 10% en_IN, 10% romanised zh_CN, 6% vi_VN, 4% it_IT, 3% id_ID, and 7% from short hand-written lists of Arabic, Greek, Pacific, West African and Turkish names.
- **Generator settings:** fact templates (`scenarios.py`), reporting habits (for example, how often a registration number is given) and text styles.
- **Paramedics:** left out, because they joined the scheme after the paper's data.

**Known limits:**
- The paper's hazard ratios are adjusted for clinical hours; this simulation has no hours data, so it uses them unadjusted.
- Issue categories in the history are drawn independently of profession.
- All history complaints are treated as closed.
- With only 2,000 practitioners, few have any history: 70 hold at least one complaint, 4 hold three or more, and the most is 11.
