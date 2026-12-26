# Synthetic data

Everything in this folder is synthetic. No real person, practitioner, registration number, workplace or notification appears here. Names come from Faker; suburbs are Faker's invented place names (for example "East Jonathan"); registration numbers all start with 99 after the prefix.

> **Not published:** `notifications/*.jsonl`, described below, is left out of this repo. The complaints are invented, but out of context they could be mistaken for real ones.

- **Seed:** `20251231` (`src/generate/config.py`)
- **Rebuild:** `python -m src.generate.make_data` (or `--no-api` for the structured files only)
- **Generator version:** v0.2; text prompt `text-v1`, check prompt `check-v2`
- **v0.2 changes (23 Dec 2026):** more history (about 30% of practitioners instead of 4%, capped at 12 each), bigger sets (200 / 50 / 50 instead of 100 / 15 / 30), the representative set balanced across risk bands, and two writer models (half Claude Opus 5.5, half Claude Sonnet 5.6) with Opus 5.5 checking every text. These are testing choices, not real-world rates (see *Testing choices* below).

## Method: labels first, text second

1. **Practitioners** (`practitioners.py`). 2,000 records. Profession and specialty counts are allocated exactly from the PRONE-HP paper's Table 1. Sex, age band and remoteness are drawn from the same table. 10 pairs of practitioners are given identical names.
2. **Complaint history** (`history.py`). A month-by-month simulation from 1 July 2020 to 30 June 2025. Each month, a practitioner's chance of a complaint is a baseline times the PRONE-HP hazard ratios (Table 2) for:
   - sex, age band, remoteness, and profession or specialty
   - number of prior complaints
   - the issue categories of complaints in the last 12 months

   Prior complaints raise the rate, so complaints cluster. The baseline is calibrated so 40% of practitioners get at least one complaint in the full history (about 30% after the NSW/QLD gap), and no one gets more than 12. This is well above the paper's 17.2 complaints per 1,000 person-years, on purpose: at the paper's rate only 70 of 2,000 practitioners had any history, too few to test triage. The hazard ratios still decide who gets complaints. Issue categories follow the Table 1 shares and outcomes follow the 2016 outcomes paper. NSW and QLD practitioners then keep only 20% of their rows, to mimic the complaints handled outside Ahpra.
3. **Notification truth records** (`notifications.py`). Each record is built from structured data, including who it is about, what the notifier knows, the issue categories and the 3–6 facts the text must contain. Practitioners are not reused inside a set. In the representative set, 40 subjects are drawn from each of five bands of approximate PRONE-HP points (≤4, 5–14, 15–24, 25–34, 35+), and in proportion to their complaint rate on 1 July 2025 within each band. In the stress-test set they are drawn in proportion to that rate. Hard cases are planted deliberately; the 15 hard-case recipes are repeated in order to make 50.
4. **Text** (`text.py`). One Claude API call per record writes the notification as the notifier would, from the truth record only, in a style and length picked from the seed. Half of each set is written by Claude Opus 5.5 and half by Claude Sonnet 5.6, split evenly inside each sampling band (`assign_writers`); a rewrite keeps the first writer. This lets triage results be compared by writer, to see whether a model does better on text from its own family. Responses are cached in `.cache/`, which git ignores.
5. **Check** (`check.py`). Code checks confirm the following, and a second Claude call (always Claude Opus 5.5) confirms every fact is stated and no new facts about the practitioner were added:
   - names, workplaces and registration numbers appear exactly
   - no other registration numbers appear
   - the text is 80–500 words
   - "Ahpra" is spelled correctly

   Failures are rewritten with feedback, up to 2 times.
6. **Online form** (`render_channels.py`). Every record is rendered as a submission to Ahpra's online "Raise a concern" form, which is what the triage step reads. Structured fields are built in code from the truth record with a per-record seed, including deliberate inconsistencies, each logged. Only the "What happened?" box is written by Claude (same writer as the legacy text) and checked by Claude Opus 5.5 against the facts, across fields and narrative. The free text from step 4 is kept as `legacy_text` for comparison. See *Online form* below.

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

### complaint_history.csv (2,441 rows)

The complaints Ahpra holds, received between 1 July 2020 and 30 June 2025. The simulation produced 4,223; 1,782 NSW/QLD rows were dropped for the coverage gap.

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
| representative.jsonl | 200 | 18 | Everyday mix of notifiers and issues; subjects balanced across risk bands (40 per band) |
| hard_cases.jsonl | 50 | 4 | Planted hard-case types, each at least 3 times |
| stress_test.jsonl | 50 | 25 | Weighted to mandatory and high-risk issues (47 of 50 high risk) |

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
| issue_categories | PRONE-HP categories, 1 or 2. **The first is the main (primary) category**, which extraction is scored on; any second is a further category. The template "bruise and numbness after a procedure; did not explain the risks" lists Procedures, then Treatment, communication and other clinical issues (changed 23 Dec 2026; labels only, no text changed) |
| summary_facts | 3–6 short facts the text must contain |
| hard_case_types | Planted types (list, may be empty). `nsw_or_qld_practitioner` is also tagged automatically in every set |
| related_complaint_id | For `refers_to_earlier_incident`: the complaint_history row the notifier refers to; otherwise null |
| high_risk_issue | True if any issue is Sexual boundaries, Substance use, Mental health, Physical health, Honesty, or Use or supply of medications, or the notification is mandatory |
| sampling_band | Band of approximate PRONE-HP points of the main practitioner, from the history Ahpra holds on 1 July 2025 (`<=4`, `5-14`, `15-24`, `25-34`, `35+`; null if not registered). Used to balance the representative set. **Not a label:** the approximation (`history.approx_points`) is not the project's scorer |

**Generated fields**

| Field | Meaning |
| --- | --- |
| channel | `online_form` for every record |
| form | The online-form submission: see *Online form* below. **This is the triage input.** |
| legacy_text | The earlier free-text notification (step 4), kept to compare form and free text on the same complaint |
| legacy_generation | `model` (the model that answered), `writer_requested` (the writer assigned; differs from `model` only if a refusal fell back to another model), `prompt_version`, `generation_date`, `style`, `target_words`, `attempt` (1 = first draft) |
| legacy_fact_check | `prompt_version`, `text_hash` (of the text checked), `passed`, `problems`, `facts_present` (one per summary fact), `history` (problems at each attempt) |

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

### Online form

> **Caveat.** The field list is an approximation (`form_model_version: "v0.2-approx"`), built from the steps shown on Ahpra's online form and Ahpra's published list of information a notifier may need to provide. **It has not been checked against the live form.** Nothing in this project opens or submits anything to the Ahpra portal.

`form` holds:

| Key | Meaning |
| --- | --- |
| form_model_version | `v0.2-approx`. v0.2 (23 Dec 2026): the witnesses, consent and raised-elsewhere answers no longer give a definite "No" (or "not able to consent") that the narrative could contradict, because the narrative writer never sees them; the extraction baseline found such clashes. The same random draws are kept, so no other field changed; the narratives and their fact checks stand, and `fact_check.fields_changed_after_check` lists the changed fields |
| fields | One key per form step, as the notifier filled it in (below) |
| planted_errors | Every deliberate inconsistency in `fields`, as `{field, type, typed_value, true_value}` |
| hard_case_types | Form-level hard cases: `field_narrative_mismatch`, or empty. The record's own `hard_case_types` still apply |
| generation | As `legacy_generation`, for the "What happened?" text (prompt `form-text-v1`) |
| fact_check | As `legacy_fact_check`, from the form check (prompt `form-check-v1`): each fact must be stated in the fields or the narrative |

**`fields`**

| Section | Fields |
| --- | --- |
| before_you_begin | `incident_state` (ACT, NSW, NT, QLD, SA, TAS, VIC, WA), `consent_to_continue` |
| privacy | `anonymous`, `may_share_my_identity_with_practitioner` |
| about_you | `first_name`, `last_name`, `email` (invented, `@example.com`; blank if anonymous), `your_role`, `position` and `organisation` (employers), `are_you_a_registered_health_practitioner`, `is_this_a_mandatory_notification` (colleagues and employers only) |
| authorised_representative | `making_this_on_behalf_of_someone_else`, `do_you_have_their_consent` |
| practitioner | A list, one per practitioner: `name`, `profession`, `workplace`, `registration_number`, as typed |
| incident | `dates` (as typed), `where`, `what_happened` (the notifier's own words), `were_there_witnesses`, `has_this_been_raised_elsewhere` {`raised_already`, `details`} |
| documents | Attachment file names only (no contents) |
| review | `submitted_at`, `declaration_accepted` |

**How the fields are made messy** (seeded per record; shares in `config.py`, all assumptions):
- `dont_know`: "don't know", "not sure", "unknown" or "?" in a registration number or workplace the notifier doesn't know (about 35% / 30% of those)
- `blank`: a known workplace or the dates left blank
- `clinic_in_name_field`: the clinic's name typed into the practitioner name field (5%)
- `wrong_profession`: a plausible wrong profession, such as "nurse" for a doctor (6%)
- `date_range`: a month or range instead of the date (10%)
- `field_narrative_mismatch` (new hard-case type, 8 records: 4 representative, 4 hard cases): the name field has a different spelling, or the dates field a different date, from the narrative. The narrative is always the correct side

Planted hard cases are typed into the fields where the notifier would enter them: the misspelt name or nickname in the name field, the wrong registration number in the number field, and so on. The messy-field perturbations are not applied to a practitioner's fields where they would undo a planted hard case.

**Error log format.** Each `planted_errors` item is `{"field": "practitioner[0].name", "type": "clinic_in_name_field", "typed_value": "Berryberg Medical Centre", "true_value": "Sue Lynch"}`. `field` is a path into `fields`; `typed_value` is what the form holds; `true_value` is what a correct reading should find (null when the truth is "not given").

**Known effect of the form:** step 1 asks for the state where the incident happened, so every form gives the practitioner's state. This narrows some hard cases: for example, a same-name pair in different states can now be told apart by state. This is realistic, because the live form asks for it.

### generation_log.json

The seed, writer and check models, prompt versions, results per set, and for each run the API calls and tokens (also per model) and an estimated cost in US$.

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

**Testing choices (agreed with the project owner on 23 Dec 2026):** these favour having enough cases to test over matching real rates.
- **History volume:** 40% of practitioners have at least one complaint in the full history (about 30% after the NSW/QLD gap), instead of the paper's overall rate.
- **Cap:** at most 12 complaints per practitioner in 5 years. Without it, the prior-complaint hazard ratios run away at the higher rate.
- **Set sizes:** 200 representative, 50 hard cases, 50 stress test.
- **Two writers:** Claude Opus 5.5 and Claude Sonnet 5.6 each write half of every set; Claude Opus 5.5 checks all texts.
- **Even risk bands:** the representative set has 40 subjects in each approximate PRONE-HP band. Real notifications are mostly low risk (the design doc says about 70%), so accuracy on this set should be reported per band, not as one overall figure.

**Known limits:**
- **Written by Claude (accepted limitation).** All notification text was written by Claude (Opus 5.5 and Sonnet 5.6) and checked by Claude (Opus 5.5), and the extraction step being tested is also Claude (Opus 5.6). Real notifications are written by people, so results on this data are likely to be better than on real notifications. See *Limitations and risks* in `docs/design.md`.
- The paper's hazard ratios are adjusted for clinical hours; this simulation has no hours data, so it uses them unadjusted.
- Issue categories in the history are drawn independently of profession.
- All history complaints are treated as closed.
- History is much denser than real life: 616 practitioners hold at least one complaint, 258 hold three or more, 132 hold seven or more, and the most is 12 (the cap).
- NSW and QLD practitioners are over-represented in the low bands of the representative set (119 of 200 subjects are NSW/QLD, against 51% of the register), because the coverage gap hides most of their history. This is the under-scoring the design doc warns about, and the triage step should flag it.
