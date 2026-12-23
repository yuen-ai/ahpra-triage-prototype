"""Thin wrapper around the Anthropic API with an on-disk response cache.

The API key is read from .env (ANTHROPIC_API_KEY) by python-dotenv and handed to the SDK.
It is never printed or written anywhere. Responses are cached under data/synthetic/.cache/
by a hash of the full request, so re-runs make no new calls.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
from datetime import date

import anthropic
from dotenv import load_dotenv

from . import config as C

FALLBACK_BETA = "server-side-fallback-2026-07-01"
STATS = {"api_calls": 0, "cache_hits": 0, "input_tokens": 0, "output_tokens": 0, "refusals": 0, "by_model": {}}
_lock = threading.Lock()
_client = None


def client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        load_dotenv(C.ROOT / ".env")
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise SystemExit("ANTHROPIC_API_KEY is not set. Put a line ANTHROPIC_API_KEY=... in .env "
                             "(see .env.example).")
        _client = anthropic.Anthropic(max_retries=4)
    return _client


def _key(params: dict) -> str:
    return hashlib.sha256(json.dumps(params, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def call(system: str, user: str, *, model: str, max_tokens: int = 4000, schema: dict | None = None,
         effort: str | None = None, fallback: bool = True) -> dict:
    """One Messages API call (or cache hit). Returns a dict with text, model (the model that
    answered, which can differ from the one asked for if a refusal fell back), stop_reason, date."""
    output_config = {"effort": effort or C.EFFORT}
    if schema:
        output_config["format"] = {"type": "json_schema", "schema": schema}
    params = {"model": model, "max_tokens": max_tokens, "system": system,
              "messages": [{"role": "user", "content": user}], "output_config": output_config}
    path = C.CACHE_DIR / f"{_key(params)}.json"
    if path.exists():
        with _lock:
            STATS["cache_hits"] += 1
        return json.loads(path.read_text(encoding="utf-8"))

    if fallback:
        resp = client().beta.messages.create(betas=[FALLBACK_BETA], fallbacks="default", **params)
    else:  # an evaluation must not be answered silently by another model
        resp = client().messages.create(**params)
    text = "".join(b.text for b in resp.content if b.type == "text").strip()
    out = {"text": text, "model": resp.model, "stop_reason": resp.stop_reason,
           "date": date.today().isoformat(), "request_id": resp._request_id,
           "input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}
    with _lock:
        STATS["api_calls"] += 1
        STATS["input_tokens"] += resp.usage.input_tokens or 0
        STATS["output_tokens"] += resp.usage.output_tokens or 0
        STATS["refusals"] += resp.stop_reason == "refusal"
        m = STATS["by_model"].setdefault(resp.model, {"calls": 0, "input_tokens": 0, "output_tokens": 0})
        m["calls"] += 1
        m["input_tokens"] += resp.usage.input_tokens or 0
        m["output_tokens"] += resp.usage.output_tokens or 0
    if resp.stop_reason == "end_turn" and text:  # only cache good answers
        C.CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


def estimated_cost() -> float:
    """US$ for the calls made in this run, at config.PRICES (cache hits are free)."""
    total = 0.0
    for model, m in STATS["by_model"].items():
        price_in, price_out = C.PRICES.get(model, max(C.PRICES.values()))
        total += m["input_tokens"] / 1e6 * price_in + m["output_tokens"] / 1e6 * price_out
    return round(total, 2)
