# PRONE-HP scoring results: 2026-12-24-score-v1

Scorer `prone-hp-v1` (plain code). Matching `2026-12-24-match-v2`, extraction `2026-12-23-v3`.

> **Caveat.** Synthetic data. The representative set is deliberately balanced across risk bands, and complaint history is far more common than in reality, so these counts do not predict real workloads. The score is the risk of another complaint, not of harm.

268 of 300 forms have at least one automatically matched practitioner to score. 163 pass every other fast-track check built so far.

## Checks

| Measure | New complaint counted | Earlier complaints only |
| --- | --- | --- |
| Pipeline score equals true score | 272/273 | 273/273 |
| NSW/QLD practitioners scored too low (missing history) | 115/151 | 116/151 |

Different (new complaint counted): N-R170: 39 (truth 38)

## True scores by band

| Band | New complaint counted: all / representative | Earlier complaints only: all / representative |
| --- | --- | --- |
| 0-4 | 0 / 0 | 45 / 40 |
| 5-9 | 4 / 3 | 36 / 16 |
| 10-14 | 44 / 34 | 33 / 24 |
| 15-19 | 52 / 30 | 28 / 21 |
| 20-24 | 28 / 24 | 27 / 21 |
| 25-29 | 41 / 32 | 31 / 21 |
| 30-34 | 37 / 25 | 38 / 22 |
| 35+ | 91 / 52 | 59 / 35 |

## If the threshold were... (new complaint counted)

| Fast-track at or below | Forms | Of them, representative | High-risk issue or mandatory (truth) | NSW/QLD | Over the threshold if the missing history were known | 30+ if it were known |
| --- | --- | --- | --- | --- | --- | --- |
| 4 | 0 | 0 | 0 | 0 | 0 | 0 |
| 9 | 3 | 3 | 0 | 2 | 0 | 0 |
| 14 | 38 | 31 | 0 | 19 | 3 | 0 |
| 19 | 68 | 52 | 0 | 32 | 9 | 3 |
| 24 | 87 | 68 | 0 | 43 | 10 | 9 |
| 29 | 112 | 92 | 0 | 66 | 32 | 32 |

## If the threshold were... (earlier complaints only)

| Fast-track at or below | Forms | Of them, representative | High-risk issue or mandatory (truth) | NSW/QLD | Over the threshold if the missing history were known | 30+ if it were known |
| --- | --- | --- | --- | --- | --- | --- |
| 4 | 33 | 31 | 0 | 18 | 5 | 0 |
| 9 | 53 | 43 | 0 | 27 | 10 | 1 |
| 14 | 75 | 59 | 0 | 36 | 11 | 4 |
| 19 | 90 | 73 | 0 | 49 | 20 | 12 |
| 24 | 108 | 88 | 0 | 62 | 28 | 22 |
| 29 | 121 | 101 | 0 | 75 | 34 | 34 |
