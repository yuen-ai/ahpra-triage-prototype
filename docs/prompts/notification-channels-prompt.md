> **How this prompt was applied (23 Dec 2026).** The project owner changed the scope before work started:
> - Only the online form is built. The phone channel (clean and ASR transcripts, officer notes) and the 75/25 channel split are left for later.
> - The 300 notifications are rewritten in place on the `data-v0.2` branch: each record gets a `form` block, and the earlier free text is kept as `legacy_text` for comparison.
> - The commit message is "Channel rendering v0.1: online form".
>
> The original prompt follows unchanged.

# Prompt for Claude Code: render synthetic notifications as online-form submissions and phone calls

Paste everything below the line into Claude Code, run from the root of the `ahpra-triage-prototype` repo.

---

I want the synthetic notifications to look like what Ahpra actually receives, so the extraction step is tested on realistic input. Ahpra receives concerns through two main channels: its online "Raise a concern" form and its phone line (1300 419 495). Add a channel-rendering layer to the synthetic data generator.

**Start in plan mode.** First inspect the repo: what's in `src/generate/`, what's already in `data/synthetic/`, and whether the tests pass. Then show me your plan, the new schemas and the estimated number of API calls before writing code.

## Ground rules

- **Do not open, call, scrape or submit anything to the live Ahpra portal** (portal.ahpra.gov.au) or phone line. Work only from the field list below.
- The ground-truth records stay exactly as they are. Channel rendering is a new layer *on top of* each truth record: same facts, different format. Do not regenerate or change existing truth data.
- Keep the existing free-text notification for each record as `channel: legacy_free_text`, so results can be compared before and after.
- Use "Ahpra" (not "AHPRA") everywhere.

## Channel 1: online form submission

Model the form on the steps and published information requirements below. This is an approximation: mark it as `form_model_version: "v0.1-approx"` and put a note in the data README that the field list has not been checked against the live form.

**Form steps (as shown on the live form):**
1. Before you begin: state/territory where the incident happened (ACT, NSW, NT, QLD, SA, TAS, VIC, WA); consent to continue (Yes/No)
2. Privacy and confidentiality
3. About you
4. Authorised representative
5. Document upload
6. Review and submit

**Information Ahpra says a notifier may need to provide** (from Ahpra's "What information do I need to provide?" page):
- the notifier's details (unless anonymous)
- details of the registered practitioner or student the concern is about
- details of the incident(s): what happened, where, and any witnesses
- date of the event(s)
- if acting on behalf of someone else, whether they have that person's consent
- if the notifier is a registered practitioner, whether this is a mandatory notification
- whether the matter has already been raised with the practitioner or another organisation
- any supporting documentation

**Output for each form submission:** a JSON object with one key per form section, holding:
- structured fields (state, notifier role, anonymous flag, practitioner name/profession/workplace/registration number as the notifier entered them, incident dates, mandatory notification yes/no, raised elsewhere yes/no, list of attachment names)
- a free-text "what happened" field written in the notifier's voice

**Realism rules for forms:**
- Notifiers fill structured fields inconsistently: blanks, "don't know", the clinic name in the practitioner field, a date range instead of a date, wrong profession
- Planted hard cases (typos, nicknames, missing or wrong registration numbers) must appear in the structured fields where the notifier would type them, not only in the narrative
- Add a new hard-case type, `field_narrative_mismatch`: the structured field and the narrative disagree (for example, a different spelling of the name, or a different date). Plant at least 5
- Attachments are listed by file name only (for example, `discharge_summary_march.pdf`); don't generate attachment contents

## Channel 2: phone call

Render the notification as a call between the notifier and an Ahpra intake officer. Produce two versions for each call:

1. `transcript_clean`: speaker-labelled turns (`OFFICER:`, `CALLER:`), with natural speech (hesitations, corrections, going back in time, emotion, off-topic remarks). The officer asks the questions from the information list above, but the caller answers out of order, sometimes vaguely, and sometimes not at all. Names are often spelled out letter by letter, and sometimes misheard and corrected
2. `transcript_asr`: the same call as a speech-to-text system would produce it: no reliable punctuation or capitalisation, occasional misrecognised words (especially names, drug names and suburbs), no speaker labels or unreliable ones. Generate this by perturbing the clean transcript in code (seeded), not with a second model call, so the errors are controlled and logged

Also store a short `officer_notes` field (3–6 lines) as an intake officer might type during the call. These sometimes leave things out or get small details wrong. Log every planted error.

## Channel mix

- Assign each truth record a channel with a fixed seed: about 75% online form and 25% phone. Put the split in a config constant; it's an assumption I'll revisit
- Mandatory notifications from employers mostly come through the form; patients and family members use both
- Hard cases should appear across both channels

## Tests to add (in `tests/test_channels.py`)

- every truth record has exactly one rendered channel (plus the legacy text)
- each `summary_fact` is reflected in the rendering (in the form fields or narrative, or in the transcript)
- planted hard-case perturbations survive rendering
- every `field_narrative_mismatch` record actually has a mismatch
- the ASR perturbations are reproducible from the seed and match the error log
- no registration number in any rendering fails the `99` prefix rule, except deliberately wrong ones flagged by `wrong_registration_number`

## Evaluation change

Update the evaluation plan (and `docs/design.md` if it describes inputs) so that extraction accuracy is reported **per channel**: online form, clean transcript, ASR transcript, legacy free text. I expect accuracy to drop from form to ASR; the size of that drop is a finding.

## Deliverables

- `src/generate/render_channels.py` and any helpers
- updated `data/synthetic/README.md` with the new schemas, the channel split, the form-model caveat and the error log format
- a chat summary: records per channel, hard cases per channel, API calls made, test results
- commit when the tests pass: "Channel rendering v0.1: online form and phone"
