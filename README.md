# ahpra-triage-prototype

A proof of concept: can Claude prepare complaints about health practitioners reliably enough that the low-risk ones can be fast-tracked, without a serious one slipping through?

> **Disclaimer:** This is an independent learning project. It is not affiliated with or endorsed by Ahpra and uses only synthetic data. The risk score reimplements PRONE-HP as published by Spittal, Bismark and Studdert (2019); the authors were not consulted and have not reviewed this work.

**Status: finished as a proof of concept, December 2026.** Read the [write-up](docs/write-up.md) for the full story.

## Results

| Measure | 300 forms written by Claude | 50 held-out forms written by a person |
| --- | --- | --- |
| High-risk or mandatory forms fast-tracked | 0 of 104 | 0 of 24 |
| Clear forms correctly fast-tracked | 44 of 44 | 8 of 13 (12 of 13 after a rule change) |
| Accuracy, lowest to highest field | 98–100% | 96–100% |
| Supporting quotes found word for word | 100% | 100% |

These results are on synthetic complaints and don't show that this would be safe on real ones. The 300 forms were used to tune the prompt. The 50 were written by one person, and the rule was changed after seeing their results, so 12 of 13 is not independent evidence.

## How it works

1. **Read:** one Claude call turns the online form into structured fields, each with an exact quote (`src/extract/`).
2. **Match:** code links the practitioner to the register (`src/match/`).
3. **Score:** code calculates the published PRONE-HP risk score (`src/score/prone_hp.py`).
4. **Decide:** code fast-tracks a form only if every check passes; otherwise it goes to a person (`src/score/fast_track.py`).
5. **Audit:** a spreadsheet lists everything fast-tracked and anything Claude flagged (`src/score/audit.py`).

**Not built:** the planned Phase 2 agent for unclear cases, checks that repeated runs agree, and pseudonymisation. The [design doc](docs/design.md) describes the full plan.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then add your ANTHROPIC_API_KEY (only needed for new Claude calls)
```

## Run it

The complaints themselves are not published (see *Data*), so the results above can be read here but not re-run from this repo alone.

```bash
pytest -q                                         # tests; those that need the complaints are skipped
python -m src.generate.make_data --no-api         # new form records without the complaint text, free
```

To run the whole pipeline, make your own set of complaints with Claude. This costs roughly US$22 and the text will differ, so the results will too. Choose a new `<id>` for each run.

```bash
python -m src.generate.make_data                              # write 300 complaints
python -m src.extract.extract --run-id <id>                   # read them with Claude
python -m src.extract.score --run-id <id>                     # score the reading
python -m src.score.safety --run-id <id2> --extraction-run <id>   # fast-track rule and safety test
python -m src.score.audit --run-id <id2> --extraction-run <id>    # audit spreadsheet
```

## Data

Everything is synthetic: no real people, registration numbers or notifications. Registration numbers follow Ahpra's format, but always start with `99` after the prefix (for example `MED9962372542`), so none is meant to match a real registration.

The truth for each form was created first, by code, and the complaint was then written from it, by Claude for the 300 and by a person for the 50. See the [data dictionary](data/synthetic/README.md).

**None of the 350 complaints is published,** nor Claude's readings of them, which quote them. They are invented, but out of context they could be mistaken for real complaints. The reports in `evals/results/` give the results.

## Layout

```
docs/write-up.md      what was built, what it showed and what it didn't
docs/design.md        the design, decisions and limitations
docs/session-notes/   working notes
data/synthetic/       register and complaint history (all invented)
data/heldout_human/   about the 50 complaints written by a person
src/generate/         makes the synthetic data and the briefs
src/extract/          reads a form with Claude, and scores the reading
src/match/            matches practitioners to the register
src/score/            risk score, fast-track rule, safety test and audit list
evals/labels/         expected outcomes, worked out by code
evals/results/        reports from each run
agent/                empty: Phase 2 was not built
tests/                automated tests
```
