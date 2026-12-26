# Ahpra notifications triage prototype: project design

Dec 20, 2026 · @Y

*This is an independent learning project. It is not affiliated with or endorsed by Ahpra and uses only synthetic data. The risk score reimplements PRONE-HP as published by Spittal, Bismark and Studdert (2019); the authors were not consulted and have not reviewed this work.*

## Summary and value proposition

This prototype tests whether Claude can prepare every Ahpra notification on day one, reliably enough that low-risk matters can be fast-tracked and staff time moves to serious cases. It also tests when an AI agent is worth its cost compared with a single model call, with results reported for both.

**Value proposition**

> Claude prepares every notification on day one (extracted, matched, history attached, risk-scored) **reliably**, so the roughly 70% low-risk matters can be fast-tracked and staff time goes to the growing number of serious cases.

“Reliably” is the claim being tested. It is defined by measurable pass criteria (see *What reliably means*), not by average accuracy. The system prepares and recommends; a human reviews and decides.

**Phases**

- **Phase 1:** a labelled evaluation suite and a single-call extraction step that meets the pass criteria.
- **Phase 2:** an agent that handles the ambiguous notifications the fixed pipeline cannot resolve, compared against the pipeline on the same hard cases.

## The problem

Notifications take months to resolve, and the delay is driven by triage and assessment workload, not by the time it takes to read a notification.

| Measure (Ahpra, 2025/26) | Value |
| --- | --- |
| Notifications received | 12,698 (about 50 per working day) |
| Notifications completed | 13,171, the most since 2010 |
| Closed within six months | 64% |
| Practitioners referred to tribunal | 295, up 53.6% on the previous year |
| Mandatory notifications | 1,118, 8.8% of received (unverified) |

Source: [Ahpra 2025/26 annual report release](https://www.ahpra.gov.au/News/2026-10-29-Ahpra-annual-report).

**Where the time goes.** Reading and coding a notification takes minutes to an hour. Most elapsed time is spent waiting for practitioner responses, clinical records, expert opinion and board meeting cycles. In 2019/20, [70.2% of notifications closed after assessment](https://ahpra.gov.au/Publications/Annual-reports/Annual-Report-2020/Notifications.aspx) with no investigation, yet they draw on the same staff as serious matters.

**Restated problem.** Shorten the time to a correct triage decision, so low-risk matters close fast and high-risk practitioners reach the Board with their full history attached.

**Assumption to test.** Faster, consistent preparation at intake lets more low-risk matters be safely fast-tracked. Ahpra already credits fast-tracking for recent gains: lower-risk Medical and Dental Board matters [finished 33 days sooner](https://ahpra.gov.au/News/2024-11-12-Annual-report-shows-progress.aspx) in 2023/24.

## Approach

A fixed pipeline handles clean notifications; an agent is used only for the exceptions the pipeline cannot resolve. Claude extracts and drafts; matching, scoring and the fast-track rule are deterministic code, so they give the same answer every time and can be explained.

*Diagram: Only clean, low-risk notifications reach the fast track (notification flow · pipeline with the Phase 2 agent for exceptions)*

Clean matches go straight to scoring; unclear matches go to the agent, and anything it cannot resolve, or that fails a fast-track check, goes to staff.

| Step | Tool | Why |
| --- | --- | --- |
| Extract practitioner, issue, notifier type | One Claude call, fixed JSON schema, a supporting quote per field | Well-defined task; no agent needed |
| Link to registration data | Matching rules: registration number, then name + profession + suburb with fuzzy matching | Auditable and cheap; ambiguous cases go to the Phase 2 agent |
| Pseudonymise | Salted hash of registration ID straight after matching | Later steps see tokens, not identities |
| Link related complaints | Same token, issue similarity, time window | Plain data engineering |
| Risk score | PRONE-HP points score as published, recalculated on each notification | Validated, repeatable, explainable |
| Fast-track rule | Code: eligible only if every check passes | Conservative by design |
| Board briefing | Claude drafts, a human approves | Good use of a model for writing; the decision stays human |
| Monitor high-risk cohort | Scheduled job | Not an agent |

**Risk model.** PRONE-HP (Spittal, Bismark and Studdert, 2019) uses sex, age, profession and specialty, number of prior complaints and complaint issue. It achieved a C-index of 0.77. Practitioners scoring 4 or less had about a 1% chance of a further complaint within 24 months; those scoring 35 or more had over 85%. The extraction schema uses the paper’s issue categories so its output feeds the score directly.

**Agent or workflow.** An agent is used where the next step depends on what the last step found and the paths cannot be listed in advance: missing registration numbers, multiple candidate matches, several practitioners in one notification, references to earlier complaints. Everywhere else a single call or plain code is used.

## What reliably means

Reliable means every output is either right or clearly flagged for a human, with zero high-risk matters wrongly fast-tracked.

Errors are not equal. A high-risk matter that is fast-tracked is dangerous; a low-risk matter sent for full assessment only costs time, which is the status quo. The system is therefore tuned to send borderline cases to people rather than to maximise average accuracy.

| Measure | Question it answers | Test on synthetic data | Draft target |
| --- | --- | --- | --- |
| Safety | Are high-risk matters ever fast-tracked? | Count of high-risk labelled cases marked eligible | 0 |
| Accuracy | Are extracted fields right? | Precision and recall per field against labels | 95% or higher per field |
| Consistency | Same answer every run? | Run each notification 3 to 5 times; measure disagreement | To be set in Phase 1 |
| Grounding | Is each field traceable to the text? | Supporting quote must appear verbatim in the notification | 100% |
| Knowing when unsure | Does it flag instead of guessing? | Of the notifications that should go to a person (below), share routed to a human; the rest count as confidently wrong. Also report clear cases routed to a person unnecessarily | 95% or higher (set 23 Dec 2026) |

**Fast-track eligibility.** A notification is eligible only if all of these hold:

- Registration match is exact or confirmed.
- Extraction is consistent across runs and every field has a verified quote.
- The issue is not on the high-risk list: sexual boundaries, substance use, impairment (mental or physical health), honesty, medication use and supply, or any mandatory notification. This applies whatever the score: the score predicts another complaint, not how serious this one is.
- The PRONE-HP score is 24 or below, for every profession (decided 24 Dec 2026). The aim is never to fast-track above a 25% chance of another complaint within two years. The paper's published model gives about 19% at 24; it reports 30–33% for scores of 25 to 29. The new complaint counts towards the score, as a complaint and as a recent issue (decided 24 Dec 2026), so the lowest possible score is 8.
- The practitioner is not registered in NSW or Queensland (decided 24 Dec 2026).

Failing any check routes the case to a person.

**Only one kind of flag from Claude blocks the fast track: doubt about who the practitioner is** (decided 26 Dec 2026, `fast-track-v3`), such as a name that differs between the form and the story, because the wrong person's history could be scored. Possible dishonesty, even as a secondary issue, always goes to a person through the high-risk list. Any other flag, such as a vague date or a notifier role that does not add up may only be the notifier's slip, so if every check above passes the form is still fast-tracked. `extract-v3` has no separate label for a name conflict, so it is recognised from Claude's wording; the next prompt version should add one. Every fast-tracked form is listed for audit with what was flagged, flagged ones first (`python -m src.score.audit`).

**Cases that should go to a person** (decided 23 Dec 2026). Where the form does not support a single confident answer, the correct outcome is human triage, not a practitioner match:

- two or more plausible register matches (for example, a same-name pair that the form's state, profession and workplace do not separate)
- a named practitioner with no register match
- a registration number that matches no one
- a structured field that contradicts the narrative (`field_narrative_mismatch`)

Routing such a case to a person is scored as correct. A confident match is scored as wrong, even if it happens to name the right practitioner. Which notifications fall in this group is worked out from what each form actually says, not from its planted hard-case type, and the list is reviewed before scoring.

**Matching rules** (decided 24 Dec 2026):

- Profession is a clue, not a requirement: a different profession does not rule a practitioner out.
- Any mismatch between the form and the register in name, workplace, state or profession is always flagged to a person to confirm.
- More than one possible practitioner always goes to a person to confirm. State and profession never separate two people with the same name; only the workplace or a registration number does.
- Different is not the same as missing. Typos count as different and are flagged, and so do short names, unless the register lists the short name as the practitioner's preferred name: that counts as a match. (The preferred-name column is part of the synthetic register; whether the real register has one is unchecked.) Missing details (surname only, first name only, blank workplace) are not flagged on their own, provided the rest points to exactly one person; matches made this way are reported separately.
- Profession mismatches are found by comparing with the register. The narrative is unlikely to reveal them, so the extraction prompt is not relied on for this. The profession is checked both as extracted and as typed on the form, so a wrong profession that Claude corrects is still flagged. Vague words ("therapist", "counsellor") contradict nothing.

**Issue categories** (decided 23 Dec 2026): the extraction may give more than one PRONE-HP category, but must choose one as the primary category, the one that best describes the main concern. Accuracy is scored on the primary category; further categories are recorded and reported (how often a true second category is found, how often extra ones are added) but are not counted as errors. Every category given, primary or not, counts towards the high-risk check, so a high-risk secondary issue still blocks fast-tracking.

**Extraction model** (decided 23 Dec 2026): Claude Opus 5.6 (`claude-opus-5-6`). In real use no notification is written by Claude, and Opus 5.6 wrote none of the test data (written by Claude Opus 5.5 and Claude Sonnet 5.6). All test text is still Claude-written, so results may be somewhat better than on real notifications; this is stated with every result.

**After deployment.** A person reviews a random weekly sample of fast-tracked cases so that any decline in performance shows up in the data, not in a later complaint.

## Phase 1: evaluation suite and extraction

Phase 1 builds the test before the prompt: labelled synthetic data and pass criteria first, then an extraction step iterated until it passes.

1. **Synthetic practitioners.** About 2,000 records: profession, specialty, sex, age, state, registration number, suburb.
2. **Synthetic complaint history.** About five years of structured past complaints, so prior counts and issue history exist for scoring.
3. **New notifications with ground-truth labels.** 200 notifications, about 91% voluntary and 9% mandatory, balanced across PRONE-HP risk bands, each generated alongside its correct extraction, match and risk label. Each is rendered as a submission to Ahpra's online "Raise a concern" form (structured fields plus a "What happened?" narrative), which is the input the extraction step reads. The earlier free-text version is kept for comparison.
4. **Planted hard cases.** 50 notifications with typos, nicknames, same-name practitioners, missing registration numbers, two practitioners in one notification, notifier who is also the employer, and NSW practitioners. The form adds one more: the structured field and the narrative disagree (`field_narrative_mismatch`).
5. **Stress-test set.** A separate set of 50 weighted toward mandatory and high-risk notifications, reported separately from the representative set.
6. **Extraction prompt and schema.** One Claude call returning JSON: practitioner details, notifier type, issue categories (PRONE-HP taxonomy), dates, and a supporting quote per field.
7. **Deterministic matching and pseudonymisation**, measured on match accuracy and the share routed to manual review.
8. **PRONE-HP scoring and the fast-track rule** applied to matched cases.
9. **Evaluation run.** Score every measure in *What reliably means*, record results per run, and iterate on the prompt until targets are met. Report extraction accuracy **per input format**: the online form (the main result) and the legacy free text, on the same notifications, so the effect of the form's structure and messy fields is measured. Report the representative set per risk band, and the form's planted field errors (for example, a clinic name in the practitioner field) as their own row. A phone channel may be added later and reported separately.

**Exit criteria.** Zero high-risk cases fast-tracked, field accuracy at or above target, 100% grounding, and a documented share of cases routed to humans.

## Phase 2: ambiguous notifications

Phase 2 adds an agent that takes the cases the pipeline cannot resolve and either resolves them with its reasoning shown or hands them to a person.

**Cases routed to the agent**

| Case | Why it needs an agent |
| --- | --- |
| No registration number, only a first name and a clinic | Unknown number of lookups; each result decides the next |
| Two or more plausible register matches | Must gather separating evidence (specialty, location, history) and decide when it has enough |
| Several practitioners in one notification | Must split the notification and handle each practitioner separately |
| Reference to an earlier incident | Must search for the earlier complaint and decide whether it is linked |
| Practitioner registered in NSW or Queensland | Must recognise the complaint-history gap and flag it rather than score confidently |

**Design**

- Built with the Claude Agent SDK as a loop over API calls.
- Read-only tools only: `search_register`, `get_history`, `get_related_complaints`, `score`. No tool can change a record.
- A step limit per case; on reaching it, the case goes to a person.
- Output: the resolution, the evidence used, and a confidence flag. The fast-track rule from Phase 1 still applies.

**Comparison.** The pipeline and the agent run on the same hard cases. Results reported: share resolved correctly, share routed to a human, share confidently wrong, and cost and time per case. This tests when the extra flexibility of an agent is worth its cost.

## Limitations and risks

The prototype proves the method on synthetic data; it does not prove performance on real notifications.

- **Synthetic data.** Notifications generated by a model may be cleaner and more uniform than real ones. Results set a lower bound on difficulty, not a performance claim. Real-data validation would need Ahpra access and approval.
- **NSW and Queensland gap.** Registration data is national, but complaints handled by the HPCA and HCCC (NSW) and the OHO (Queensland) are not in Ahpra’s history. Practitioners with complaints there will be under-scored. The design flags this rather than hiding it.
- **NSW and Queensland practitioners cannot be fast-tracked (accepted limitation, 24 Dec 2026).** Because of that gap their scores can be too low, so they always go to a person. The design therefore saves no triage time for those two states.
- **Claude writes the test data and Claude reads it (accepted limitation, 23 Dec 2026).** Every synthetic notification was written by Claude (Opus 5.5 and Sonnet 5.6) and checked by Claude (Opus 5.5), and the extraction step is also Claude (Opus 5.6). Real notifications are written by people. Claude may find Claude-written text easier to read: more regular phrasing, facts stated cleanly even in the "messy" styles. Accuracy on this suite is therefore likely to be higher than on real notifications. Mitigations: the extraction model wrote none of the test data, the planted errors are made by code rather than by Claude, and accuracy is reported by writer model. Before any real use, the results must be confirmed on human-written notifications. Every reported result carries this caveat.
- **Some clear forms go to a person unnecessarily (accepted limitation, 24 Dec 2026).** (Changed 26 Dec 2026: flags alone no longer send a form to a person unless the practitioner is in doubt; see Fast-track eligibility.) On the 300 synthetic forms, 8 are sent only because Claude flagged them. This is accepted at this stage: an unnecessary check costs staff time, which is a lower risk than a form wrongly treated as low-risk that no person sees.
- **PRONE-HP predicts complaints, not harm.** This prototype uses complaint risk as a proxy for risk of harm to the public. That is an assumption: the two overlap but are not the same, and the score is labelled as complaint risk on every briefing.
- **Uneven model performance by profession.** PRONE-HP’s positive predictive value was about 92 to 93% for doctors and dentists, moderate for chiropractors and psychologists, and poor for nurses and most other professions. Scores will carry a profession-level confidence note, or scope may be limited to medical and dental.
- **Fairness.** Sex and age are predictors in PRONE-HP. Their use needs explicit justification before any Board use.
- **Model variability.** Claude’s outputs can differ between runs. Consistency testing and the conservative fast-track rule manage this; they do not remove it.
- **Human oversight.** The system recommends a pathway and never makes a regulatory decision. Any real deployment would need privacy, automated decision-making and records review.

## Out of scope

- Investigation, expert opinion and tribunal stages.
- Any automated regulatory decision.
- Real notification or registration data.
- NSW and Queensland complaint handling processes.
- Validating PRONE-HP itself; the published model is used as given.

## Open questions

- [ ] Final pass targets for consistency and “knowing when unsure”.
- [x] PRONE-HP threshold for fast-track eligibility: 24 or below (24 Dec 2026).
- [ ] Scope: all professions with confidence notes, or medical and dental only.
- [ ] Size of the hard-case and stress-test sets.

## Sources

- Spittal MJ, Bismark MM, Studdert DM. [Identification of practitioners at high risk of complaints to health profession regulators](https://doi.org/10.1186/s12913-019-4214-y). BMC Health Serv Res. 2019;19:380.
- Spittal MJ, Studdert DM, Paterson R, Bismark MM. [Outcomes of notifications to health practitioner boards: a retrospective cohort study](https://doi.org/10.1186/s12916-016-0748-6). BMC Med. 2016;14:198.
- [Ahpra 2025/26 annual report release](https://www.ahpra.gov.au/News/2026-10-29-Ahpra-annual-report)
- [Ahpra annual report 2019/20: notifications](https://ahpra.gov.au/Publications/Annual-reports/Annual-Report-2020/Notifications.aspx)
- [Ahpra: annual report shows progress (2024)](https://ahpra.gov.au/News/2024-11-12-Annual-report-shows-progress.aspx)
- [Lander & Rogers: Ahpra 2024/25 notifications and mandatory reporting](https://landers.com.au/legal-insights-news/Regulatory-update-AHPRA-reports-significant-increase-in-notifications-and-mandatory-reporting)
