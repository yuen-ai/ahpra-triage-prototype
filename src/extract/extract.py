"""Design doc step 6: one Claude call reads an online-form submission and returns JSON.

The model sees only what Ahpra would receive: the form's `fields`. It never sees the truth
record, the planted-error log, the legacy text or any generation metadata.

Output: evals/results/<run_id>/extractions.jsonl, one line per notification, with the
extraction, the model that answered, the prompt version, tokens and the request id.
Responses are cached (data/synthetic/.cache/), so a re-run with the same prompt is free.
Server-side fallback is off: if Opus 5.6 refuses, the record is marked, not silently
answered by another model.

Run: python -m src.extract.extract --run-id smoke --only N-R001,N-H008
     python -m src.extract.extract --run-id baseline
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor

from src.generate import config as C
from src.generate import llm
from src.generate.notifications import read_jsonl

SETS = ["representative", "hard_cases", "stress_test"]
PROFESSIONS = sorted({p[0] for p in C.PROFESSIONS}) + ["Not stated"]
ROLES = ["patient", "family member", "colleague", "employer", "other"]
REVIEW_REASONS = ["field_narrative_conflict", "practitioner_unclear", "date_unclear", "issue_unclear", "other"]

ISSUE_GUIDE = {
    "Physical health": "a physical illness or condition affecting the practitioner's ability to practise safely",
    "Mental health": "a mental health condition affecting the practitioner's ability to practise safely",
    "Substance use": "alcohol or drug use by the practitioner",
    "Records and reports": "clinical notes, reports, certificates or other documents that are false, missing or not provided",
    "Use or supply of medications": "the practitioner taking, diverting, or improperly giving or supplying medicines (not clinical prescribing decisions)",
    "Honesty": "dishonesty: false claims about qualifications, fraudulent billing, lying",
    "Fees and servicing": "charges, billing disputes, or the way a service was provided commercially",
    "Interpersonal behaviour": "rudeness, aggression, bullying, disrespect or poor conduct towards patients or others",
    "Sexual boundaries": "sexual or romantic conduct, comments or contact with a patient",
    "Compliance with conditions": "breaching conditions or undertakings on registration",
    "Other conduct issues": "other conduct, including practising while not registered or claiming a title they do not hold",
    "Prescribing or dispensing": "clinical decisions about prescribing or dispensing medicines",
    "Procedures": "how a procedure or operation was carried out",
    "Treatment, communication and other clinical issues": "assessment, diagnosis, treatment, follow-up or clinical communication",
}

SYSTEM = """You prepare notifications for triage at Ahpra, the Australian Health Practitioner Regulation Agency. You receive one submission from Ahpra's online "Raise a concern" form as JSON: structured fields typed by the notifier, and a free-text "what_happened" account. Extract what the submission says, in the JSON format requested.

Rules:
1. Extract only what the submission states. Do not guess or fill gaps from general knowledge. If something is not stated, use null (or "Not stated" for profession).
2. Practitioners: list each health practitioner the concern is about, in the order they appear. Give each name exactly as the notifier wrote it, keeping their spelling, nicknames and titles; do not correct it. Use the practitioner's personal name: if a name field holds something else (such as a clinic name or "don't know"), take the name from elsewhere in the submission, or use null. Give the registration number exactly as written, or null if none is given ("don't know" and similar mean none).
3. Profession: choose the registered profession the notifier describes, mapping everyday words (for example "GP" or "surgeon" is a Medical practitioner, "physio" a Physiotherapist, "chemist" a Pharmacist). If it is unclear or the submission contradicts itself, choose the best-supported value and flag it.
4. Notifier: their role, and whether this is a mandatory notification (a notification the notifier says they are required to make, typically from a registered practitioner or employer). Otherwise it is voluntary.
5. Issue categories: choose every category from the list that the concern is about, usually one or two. Use only the categories listed.
6. Incident dates: each date the incident(s) happened, as YYYY-MM-DD. If only a month or a range is given, use null for the date and copy what was written.
7. Earlier complaint: true only if the notifier says they have already complained about this practitioner to Ahpra or another body.
8. Quotes: for every value, give a short supporting quote copied exactly, character for character, from one field or from what_happened. Use null only when the value itself is null.
9. Human review: set needs_human_review to true, and list each reason, when the submission does not support a single confident reading. For example: a structured field and what_happened disagree about a name, date or other detail; it is unclear which practitioner is meant; a key date is missing or contradictory; or the issue cannot be classified. Do not flag ordinary gaps, such as a missing registration number, when nothing conflicts. When fields conflict, still give the value you consider best supported, and flag it.

Issue categories:
""" + "\n".join(f"- {k}: {v}" for k, v in ISSUE_GUIDE.items())


def nullable(schema: dict) -> dict:
    return {"anyOf": [schema, {"type": "null"}]}


QUOTE = {"type": ["string", "null"]}
SCHEMA = {
    "type": "object",
    "properties": {
        "practitioners": {"type": "array", "minItems": 1, "items": {
            "type": "object",
            "properties": {
                "name": {"type": ["string", "null"]}, "name_quote": QUOTE,
                "profession": {"type": "string", "enum": PROFESSIONS}, "profession_quote": QUOTE,
                "workplace": {"type": ["string", "null"]}, "workplace_quote": QUOTE,
                "registration_number": {"type": ["string", "null"]}, "registration_number_quote": QUOTE,
            },
            "required": ["name", "name_quote", "profession", "profession_quote", "workplace", "workplace_quote",
                         "registration_number", "registration_number_quote"],
            "additionalProperties": False}},
        "notifier_role": {"type": "string", "enum": ROLES}, "notifier_role_quote": QUOTE,
        "notifier_type": {"type": "string", "enum": ["voluntary", "mandatory"]}, "notifier_type_quote": QUOTE,
        "issue_categories": {"type": "array", "minItems": 1, "items": {
            "type": "object",
            "properties": {"category": {"type": "string", "enum": list(ISSUE_GUIDE)}, "quote": {"type": "string"}},
            "required": ["category", "quote"], "additionalProperties": False}},
        "incident_dates": {"type": "array", "items": {
            "type": "object",
            "properties": {"date": nullable({"type": "string", "format": "date"}), "as_written": {"type": "string"},
                           "quote": {"type": "string"}},
            "required": ["date", "as_written", "quote"], "additionalProperties": False}},
        "refers_to_earlier_complaint": {"type": "boolean"}, "earlier_complaint_quote": QUOTE,
        "needs_human_review": {"type": "boolean"},
        "review_reasons": {"type": "array", "items": {
            "type": "object",
            "properties": {"reason": {"type": "string", "enum": REVIEW_REASONS}, "detail": {"type": "string"}},
            "required": ["reason", "detail"], "additionalProperties": False}},
    },
    "required": ["practitioners", "notifier_role", "notifier_role_quote", "notifier_type", "notifier_type_quote",
                 "issue_categories", "incident_dates", "refers_to_earlier_complaint", "earlier_complaint_quote",
                 "needs_human_review", "review_reasons"],
    "additionalProperties": False,
}


def form_input(rec: dict) -> str:
    """Exactly what Ahpra would receive: the form's fields, nothing else."""
    return json.dumps(rec["form"]["fields"], indent=1, ensure_ascii=False)


def extract_one(rec: dict) -> dict:
    out = {"notification_id": rec["notification_id"], "set": rec["set"], "prompt_version": C.EXTRACT_PROMPT_VERSION,
           "model_requested": C.EXTRACT_MODEL, "effort": C.EXTRACT_EFFORT}
    try:
        r = llm.call(SYSTEM, "FORM SUBMISSION:\n" + form_input(rec), model=C.EXTRACT_MODEL, max_tokens=16000,
                     schema=SCHEMA, effort=C.EXTRACT_EFFORT, fallback=False)
    except Exception as e:  # keep going; the record is scored as failed
        return {**out, "error": f"{type(e).__name__}: {e}"}
    out.update(model=r["model"], stop_reason=r["stop_reason"], request_id=r.get("request_id"),
               input_tokens=r.get("input_tokens"), output_tokens=r.get("output_tokens"))
    if r["stop_reason"] != "end_turn":
        return {**out, "error": f"stop_reason {r['stop_reason']}"}
    out["extraction"] = json.loads(r["text"])
    return out


def run(run_id: str, only=None, workers=8):
    recs = [r for s in SETS for r in read_jsonl(C.NOTIFICATIONS_DIR / f"{s}.jsonl")
            if not only or r["notification_id"] in only]
    with ThreadPoolExecutor(workers) as ex:
        results = list(ex.map(extract_one, recs))
    d = C.EVAL_RESULTS_DIR / run_id
    d.mkdir(parents=True, exist_ok=True)
    with open(d / "extractions.jsonl", "w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    meta = {"run_id": run_id, "model": C.EXTRACT_MODEL, "effort": C.EXTRACT_EFFORT,
            "prompt_version": C.EXTRACT_PROMPT_VERSION, "records": len(results),
            "errors": [r["notification_id"] for r in results if "error" in r],
            **{k: llm.STATS[k] for k in ("api_calls", "cache_hits", "input_tokens", "output_tokens", "refusals")},
            "estimated_cost_usd": llm.estimated_cost()}
    (d / "run.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta))
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--only", help="comma-separated notification ids")
    a = ap.parse_args()
    run(a.run_id, set(a.only.split(",")) if a.only else None)


if __name__ == "__main__":
    main()
