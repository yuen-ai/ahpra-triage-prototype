# ahpra-triage-prototype

> **Disclaimer:** This is an independent learning project. It is not affiliated with or endorsed by Ahpra and uses only synthetic data. The risk score reimplements PRONE-HP as published by Spittal, Bismark and Studdert (2019); the authors were not consulted and have not reviewed this work.

## Summary

This project is a prototype pipeline for triaging synthetic notifications about registered health practitioners. It generates realistic synthetic notifications, uses Claude to extract structured fields from the free text, matches each notification to a practitioner record using fuzzy matching, and calculates a recurrence risk score by reimplementing the published PRONE-HP model. An evaluation suite with hand-labelled examples measures how accurate extraction, matching and scoring are, so changes can be checked against a fixed baseline.

## Phases

- **Phase 1: Eval suite and extraction.** Build the synthetic dataset, labelled evaluation sets, and the extraction, matching and scoring steps, with results recorded in `evals/results/`.
- **Phase 2: Agent for ambiguous notifications.** Add an agent that handles notifications the Phase 1 pipeline cannot resolve with confidence, such as unclear practitioner identity or missing details.

## Synthetic data

All data in this repo is synthetic: no real people, real registration numbers or real notifications appear anywhere. Registration numbers follow Ahpra's format (a three-letter profession prefix and 10 digits), but every number starts with `99` after the prefix (for example `MED9962372542`), so none can match a real registration.

Each notification's ground truth is generated first, as structured data, by seeded Python code. Claude is used only to write the free text from that truth record, so the labels are correct by construction. The data dictionary, sources and assumptions are in [data/synthetic/README.md](data/synthetic/README.md).

```bash
python -m src.generate.make_data           # rebuild everything (API calls are cached)
python -m src.generate.make_data --no-api  # structured data only
pytest -q                                  # validate the data and the matching rules
python -m src.match.evaluate --run-id <id> --extraction-run 2026-12-23-v3  # match and score (no API calls)
python -m src.score.safety --run-id <id> --extraction-run 2026-12-23-v3    # fast-track rule and safety test (no API calls)
```

## Layout

```
docs/              project notes and design docs
data/synthetic/    generated synthetic notifications and practitioner records
src/generate/      synthetic data generation
src/extract/       structured field extraction from notification text
src/match/         practitioner record matching
src/score/         PRONE-HP risk score, fast-track rule and safety test
evals/labels/      hand-labelled evaluation examples
evals/results/     evaluation run outputs
agent/             Phase 2 agent
tests/             data validation tests
```

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then add your ANTHROPIC_API_KEY
```
