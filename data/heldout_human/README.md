# Human-written held-out set

50 made-up complaints, written by a person from briefs, used once to test the finished prompt. **The stories are not published.** They are invented, but out of context they could be mistaken for real complaints. Only the summary reports are in `evals/results/`.

The briefs were made by `python -m src.generate.heldout_human` (no API calls), which needs the 300 tuning complaints to be present. They use the same register and fact templates, so this set tests people's wording, not new kinds of complaint.
