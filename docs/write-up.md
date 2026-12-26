# Can Claude review and prepare Ahpra notifications safely enough to fast-track the low-risk ones?

*A proof of concept, 20–26 December 2026. This is an independent learning project, not affiliated with or endorsed by Ahpra, and it uses only synthetic data. The risk score reimplements PRONE-HP as published by Spittal, Bismark and Studdert (2019); the authors were not consulted and have not reviewed this work.*

## The short answer

**The approach works on synthetic complaints, and it is worth testing further. It is not evidence that it would be safe on real ones.**

* No high-risk or mandatory complaint was fast-tracked: 0 of 104 on the 300 Claude-written forms, and 0 of 24 on 50 forms written by a person.
* Every field Claude extracted met the 95% accuracy target on both sets, and every supporting quote was found word for word in the form.
* Human writing was harder in one way. Claude asked for a person's help on 15 of 36 clear forms (42%), against 8 of 260 (3%) on Claude-written forms.
* Three things were planned and not done: checking that Claude gives the same answer twice, removing identities after matching, and the Phase 2 agent for unclear cases.

## The problem

Ahpra received 12,698 notifications (complaints) about health practitioners in 2025/26, and 64% were closed within six months. In 2019/20, about 70% closed after assessment with no investigation, yet they draw on the same staff as serious matters. Sources are in the [design doc](design.md).

The idea is to have Claude review and prepare each notification on day one, so that clearly low-risk matters can move quickly and staff time goes to serious ones. The two possible mistakes are not equal. Sending a low-risk matter to a person costs time. Fast-tracking a serious one could cause harm, so whenever there is real doubt the system sends the form to a person.

## How it works

Claude does one job: reading. Everything that decides an outcome is ordinary code, which gives the same answer every time and can be explained.

1. **Read.** One Claude call turns the online form into structured fields, with an exact quote for each and a note of anything that doesn't add up.
2. **Match.** Code links the practitioner to the register. Any difference in name, workplace, state or profession goes to a person, and so does more than one possible match.
3. **Score.** Code calculates the PRONE-HP score, which estimates the chance of another complaint.
4. **Decide.** Code fast-tracks the form only if every check passes.
5. **Audit.** A spreadsheet lists every fast-tracked form with its reasons, anything Claude flagged, and boxes for a reviewer.

**A form goes to a person if any of these is true:**

* The issue is high-risk: sexual boundaries, substance use, mental or physical health, honesty, or misuse of medicines. A secondary issue counts.
* It is a mandatory notification.
* The PRONE-HP score is over 24. At 24, the published model gives about a 19% chance of another complaint within two years.
* The practitioner is not clearly matched, or Claude doubts who they are.
* A supporting quote is not in the form.
* The practitioner is in NSW or Queensland, because Ahpra does not hold most of their complaint history.

## How it was tested

|Set|Forms|Written by|Used for|
|-|-|-|-|
|Tuning set|300|Claude Opus 5.5 and Sonnet 5.6|Building and improving the prompt|
|Held-out set|50|One person (the project author), from briefs|One test of the finished prompt|

The truth for each form was created first, by code, and the complaint was written from it. Claude Opus 5.6 did the reading and wrote none of the test complaints. Where the person's story departed from the brief, the truth was changed to match what they wrote, before the forms were scored.

There were also 192 planted matching cases, and a check of all 2,000 synthetic practitioners against every kind of complaint.

## Results

### Reading and matching

|Measure|Tuning set (300)|Held-out set (50)|Target|
|-|-|-|-|
|Accuracy, lowest to highest field|98–100%|96–100%|95%|
|Main issue category correct|99%|98%|95%|
|Quotes found word for word|2,096 of 2,096|363 of 363|100%|
|Forms with a conflict between box and story, flagged|12 of 12|5 of 5|95%|
|Fast-tracked with the wrong practitioner|0|0|0|

All 192 planted matching cases were handled as intended.

### Fast-tracking

|Measure|Tuning set|Held-out, first test|Held-out, final rule|
|-|-|-|-|
|High-risk or mandatory forms fast-tracked|0 of 104|**0 of 24**|0 of 24|
|Clear forms correctly fast-tracked|44 of 44|**8 of 13**|12 of 13|

**The first test is the fair one.** The final rule was changed after seeing those results, so the last column shows what the change does, not how well it would do on new forms. The tuning-set figures are the same under the first and final rules.

Across all 56,000 combinations of practitioner and complaint type, the rule itself never fast-tracked one it should not have. That check assumes a perfect reading and match.

## What I learned

**1. Human writing was messier in ways the synthetic data missed.** The planted errors were tidy: a misspelt name, a wrong date. Real slips were things like two names in one box, a surname that changed halfway through, accents left out, or a "manager" who sounded like a receptionist. Accuracy held up, but Claude found far more that didn't add up. Some of that came from the test itself, because the briefs and pre-filled boxes sometimes clashed with the story.

**2. Differentiating must-stop flags and audit-only flags is a judgement call.** At first, any flag from Claude sent the form to a person. That alone held back 4 of the 13 clear held-out forms, over things like vague dates or roles that didn't add up. The final rule lets those through and lists them for audit. It still stops a form when there is doubt about who the practitioner is, because the wrong person's history could be scored.

**3. The categories need human judgement.** One made-up complaint was about a doctor's remarks on a patient's weight. Is that a sexual boundaries issue or an insult? I classified it as an insult (interpersonal behaviour), but Ahpra might see it differently. The answer decides whether the form is fast-tracked. Claude can apply a rule consistently, but people have to write the rule.

**4. "Zero errors" needs its sample size next to it.** With 0 misses in 24 forms, the true miss rate could still be as high as about 12%. On the tuning set, only 7 of the 104 serious forms depended on Claude's reading alone; the rest failed another check too. The held-out set was built to be tougher on this point, with 18.

**5. Making up plausible data is hard.** The first briefs included colleagues who didn't know where the practitioner worked. The writer spotted this; the automated checks had not. The 300 tuning forms were made the same way and probably contain similar oddities. A more reliable test would use a larger sample of real historical notifications, with Ahpra's approval.

## Limits

* **No real notifications were used.** Nothing here predicts performance, workload or time saved at Ahpra.
* **One person wrote the held-out set**, from briefs, so it tests one writing style. The notifications were also written in one go and since the stories are synthetic, there is probably less emotion and detail than in a real story.
* **Repeat runs were not tested.** The design requires Claude to give consistent answers before a form is fast-tracked. That check was not built.
* **Name conflicts are found from the wording of Claude's flags.** This caught all nine name problems in the 350 forms, but a differently worded one could slip through. The next prompt version should give them their own label.
* **PRONE-HP predicts complaints, not harm.** It is much less reliable for nurses than for doctors and dentists, and it uses sex and age, which would need justifying before any real use.
* **NSW and Queensland are never fast-tracked.** Ahpra doesn't hold most of their complaint history, so their notifications always go to a person.

## What was not built as part of the proof-of-concept

* **Phase 2 agent** for unclear matches and missing details. These cases go to a person instead, so the comparison between an agent and a single call was not made.
* **Pseudonymisation** after matching.
* **Linking related complaints**, Board briefings, and monitoring of high-risk practitioners.

## If someone picked this up

1. Add a separate label for name conflicts to the prompt.
2. Run each form 3 to 5 times and measure how often the answers differ.
3. Test on new forms by several writers. The code that makes briefs for writers is in `src/generate/heldout_human.py`.
4. Have people who do triage check the category rules and the fast-track rule.
5. Have people who do triage review the audit file and agree on a process to manage the audit flags.
6. With Ahpra's approval and a privacy review, test on real historical notifications.
7. Repeat and improve over several rounds before considering live use.

## Cost

About US$37 in API calls for the whole project, most of it generating data and improving the prompt. Reading one form costs about 3 US cents.

## Where the evidence is

None of the 350 complaints is published. They are invented, but out of context they could be mistaken for real ones. The reports below give the results.

|Result|File|
|-|-|
|Reading, tuning set|[`2026-12-23-v3`](../evals/results/2026-12-23-v3/report.md)|
|Matching|[`2026-12-24-match-v2`](../evals/results/2026-12-24-match-v2/report.md)|
|Scoring|[`2026-12-24-score-v1`](../evals/results/2026-12-24-score-v1/report.md)|
|Reading, held-out set|[`2026-12-26-heldout-v3`](../evals/results/2026-12-26-heldout-v3/report.md)|
|Fast-tracking, held-out, first test|[`2026-12-26-heldout-safety`](../evals/results/2026-12-26-heldout-safety/report.md)|
|Fast-tracking, held-out, final rule|[`2026-12-26-heldout-safety-v3`](../evals/results/2026-12-26-heldout-safety-v3/report.md)|
|Fast-tracking, tuning set, final rule|[`2026-12-26-safety-v3`](../evals/results/2026-12-26-safety-v3/report.md)|

The reading report for the tuning set was scored on 23 December, before the list of forms that should go to a person was updated. It shows 10 of 279 clear forms flagged; with the current list it is 8 of 260, the figure used above.

