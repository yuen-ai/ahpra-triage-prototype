# ahpra-triage-prototype

> **Disclaimer:** This is an independent learning project. It is not affiliated with or endorsed by Ahpra and uses only synthetic data. The risk score reimplements PRONE-HP as published by Spittal, Bismark and Studdert (2019); the authors were not consulted and have not reviewed this work.

## Summary

This project is a prototype pipeline for triaging synthetic notifications about registered health practitioners. It generates realistic synthetic notifications, uses Claude to extract structured fields from the free text, matches each notification to a practitioner record using fuzzy matching, and calculates a recurrence risk score by reimplementing the published PRONE-HP model. An evaluation suite with hand-labelled examples measures how accurate extraction, matching and scoring are, so changes can be checked against a fixed baseline.

## Phases

- **Phase 1: Eval suite and extraction.** Build the synthetic dataset, labelled evaluation sets, and the extraction, matching and scoring steps, with results recorded in `evals/results/`.
- **Phase 2: Agent for ambiguous notifications.** Add an agent that handles notifications the Phase 1 pipeline cannot resolve with confidence, such as unclear practitioner identity or missing details.

## Layout

```
docs/              project notes and design docs
data/synthetic/    generated synthetic notifications and practitioner records
src/generate/      synthetic data generation
src/extract/       structured field extraction from notification text
src/match/         practitioner record matching
src/score/         PRONE-HP risk score
evals/labels/      hand-labelled evaluation examples
evals/results/     evaluation run outputs
agent/             Phase 2 agent
```

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then add your ANTHROPIC_API_KEY
```
