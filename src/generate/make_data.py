"""Build all synthetic data in order with the fixed seed (config.SEED).

  1. practitioners   -> data/synthetic/practitioners.csv
  2. history         -> data/synthetic/complaint_history.csv (+ registration_status)
  3. notifications   -> data/synthetic/notifications/*.jsonl (truth records)
  4. text            -> adds `legacy_text` + `legacy_generation` via the Claude API (cached)
  5. check           -> adds `legacy_fact_check`; regenerates failures
  6. render_channels -> adds `channel` + `form` (online form; narrative via the Claude API, checked)

Run: python -m src.generate.make_data            (all steps)
     python -m src.generate.make_data --no-api   (steps 1-3 only; no API calls)
"""
import argparse
import json
from datetime import date

from . import check, history, llm, notifications, practitioners, render_channels, text
from . import config as C


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-api", action="store_true", help="build structured data only")
    a = ap.parse_args()
    print(f"seed {C.SEED}")
    practitioners.main()
    history.main()
    notifications.main()
    if a.no_api:
        render_channels.run(no_api=True)
        return
    text.run()
    summary = check.run()
    forms = render_channels.run()
    path = C.DATA_DIR / "generation_log.json"
    log = json.loads(path.read_text()) if path.exists() else {"runs": []}
    log.pop("model", None)
    log.update(seed=C.SEED, writer_models=list(C.WRITER_MODELS), check_model=C.CHECK_MODEL,
               text_prompt=C.TEXT_PROMPT_VERSION, check_prompt=C.CHECK_PROMPT_VERSION, sets=summary,
               form_model=C.FORM_MODEL_VERSION, form_text_prompt=C.FORM_TEXT_PROMPT_VERSION,
               form_check_prompt=C.FORM_CHECK_PROMPT_VERSION, forms=forms)
    log["runs"].append({"date": date.today().isoformat(), "step": "make_data", **llm.STATS,
                        "estimated_cost_usd": llm.estimated_cost()})
    path.write_text(json.dumps(log, indent=2) + "\n")
    print(json.dumps(log, indent=2))


if __name__ == "__main__":
    main()
