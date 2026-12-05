"""
Optional LLM layer (free tiers). The core engine never depends on it: if no key is set or a
rate limit is hit, every feature falls back to the local, deterministic path.

* Gemini (Google AI Studio, free tier): reads photos / scanned PDFs of documents and returns each
  fact WITH the exact quote it was read from (provenance). Also writes plain-language explanations.
* Groq (free tier, text only): fallback for explanations and for reading document text.

Keys are read from environment variables (or a .env file): GEMINI_API_KEY, GROQ_API_KEY.
Model names can be changed with GEMINI_MODEL / GROQ_MODEL if Google or Groq rename them.
"""
from __future__ import annotations

import base64
import json
import os
import re

import requests

from evidence import ATTRIBUTES, DOC_TYPES, Fact

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

GEMINI_MODELS = [m for m in [os.getenv("GEMINI_MODEL"), "gemini-flash-latest", "gemini-2.5-flash"] if m]
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
TIMEOUT = 60


def keys():
    return {"gemini": os.getenv("GEMINI_API_KEY", ""), "groq": os.getenv("GROQ_API_KEY", "")}


class LLMError(RuntimeError):
    pass


# ----------------------------------------------------------------------------- raw calls
def _gemini(parts: list, json_mode=True) -> str:
    key = keys()["gemini"]
    if not key:
        raise LLMError("GEMINI_API_KEY not set")
    body = {"contents": [{"parts": parts}], "generationConfig": {"temperature": 0}}
    if json_mode:
        body["generationConfig"]["responseMimeType"] = "application/json"
    last = None
    for model in GEMINI_MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        r = requests.post(url, headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                          json=body, timeout=TIMEOUT)
        if r.status_code == 404:
            last = f"model {model} not found"
            continue
        if r.status_code == 429:
            raise LLMError("Gemini free-tier rate limit reached; try again in a minute")
        if not r.ok:
            raise LLMError(f"Gemini error {r.status_code}: {r.text[:200]}")
        try:
            return r.json()["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError):
            raise LLMError(f"Unexpected Gemini response: {r.text[:200]}")
    raise LLMError(last or "Gemini unavailable")


def _groq(prompt: str, json_mode=False) -> str:
    key = keys()["groq"]
    if not key:
        raise LLMError("GROQ_API_KEY not set")
    body = {"model": GROQ_MODEL, "temperature": 0, "messages": [{"role": "user", "content": prompt}]}
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    r = requests.post("https://api.groq.com/openai/v1/chat/completions",
                      headers={"Authorization": f"Bearer {key}"}, json=body, timeout=TIMEOUT)
    if r.status_code == 429:
        raise LLMError("Groq free-tier rate limit reached; try again in a minute")
    if not r.ok:
        raise LLMError(f"Groq error {r.status_code}: {r.text[:200]}")
    return r.json()["choices"][0]["message"]["content"]


def _json(text: str):
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M)
    return json.loads(text)


# ----------------------------------------------------------------------------- document reading
EXTRACT_PROMPT = """You read Indian government documents for an eligibility audit.
Return JSON: {"doc_type": one of %s, "issued": "YYYY-MM-DD or null",
 "facts": [{"attribute": one of %s, "value": ..., "quote": "exact text copied from the document",
            "location": "e.g. line 5 or 'top right'", "confidence": 0.0-1.0}]}
Rules: copy quotes EXACTLY; never guess a value that is not printed; annual_income in rupees as a number;
age as a number (compute from date of birth, today is %s); gender male/female/transgender;
caste one of SC/ST/OBC/EWS/General; bpl true/false; disability as a percentage number;
occupation one of farmer/student/fisherman/artisan/construction_worker/street_vendor/unorganised_worker/ex_serviceman/entrepreneur/unemployed;
marital one of married/single/widow; state as the full Indian state name."""


def extract_facts_llm(data: bytes, mime: str, document: str, text: str | None = None) -> list[Fact]:
    from datetime import date
    prompt = EXTRACT_PROMPT % (list(DOC_TYPES), list(ATTRIBUTES), date.today().isoformat())
    try:
        if text is None:
            raw = _gemini([{"text": prompt}, {"inline_data": {"mime_type": mime, "data": base64.b64encode(data).decode()}}])
            method = "gemini-vision"
        else:
            try:
                raw = _gemini([{"text": prompt + "\n\nDOCUMENT TEXT:\n" + text[:15000]}])
                method = "gemini-text"
            except LLMError:
                raw = _groq(prompt + "\n\nDOCUMENT TEXT:\n" + text[:15000], json_mode=True)
                method = "groq-text"
        out = _json(raw)
    except (LLMError, ValueError, requests.RequestException) as e:
        raise LLMError(str(e))
    doc_type = out.get("doc_type") if out.get("doc_type") in DOC_TYPES else "self_declared"
    facts = []
    for f in out.get("facts", []):
        if f.get("attribute") not in ATTRIBUTES or f.get("value") in (None, ""):
            continue
        conf = min(float(f.get("confidence", 0.8)), 0.9)  # an LLM reading is never treated as certain
        facts.append(Fact(f["attribute"], f["value"], doc_type, document, str(f.get("location", "")),
                          str(f.get("quote", ""))[:300], out.get("issued"), method, conf))
    return facts


# ----------------------------------------------------------------------------- explanations
def template_explanation(d: dict) -> str:
    lines = [f"Decision for '{d['scheme']['name']}': {d['decision']} (estimated probability of eligibility "
             f"{d['p_eligible']:.0%})."]
    for g in d["groups"]:
        for c in g["criteria"]:
            mark = {"met": "✔ met", "not_met": "✘ not met", "conflict": "⚠ sources disagree", "missing": "? no evidence"}[c["status"]]
            lines.append(f"- {c['rule']}: {mark}")
    for c in d["conflicts"]:
        lines.append(f"- Conflict: {c['summary']}")
    for r in d["reasons"]:
        lines.append(f"- Next step: {r}")
    return "\n".join(lines)


def explain(d: dict, language: str = "English") -> tuple[str, str]:
    """Returns (text, method)."""
    base = template_explanation(d)
    if not (keys()["gemini"] or keys()["groq"]):
        return base, "template (no API key)"
    prompt = (f"Explain this government-scheme eligibility decision to the citizen in simple {language}, "
              f"in at most 8 short sentences. Do not add facts that are not in the record. Say clearly what "
              f"they should do next.\n\nDECISION RECORD:\n{base}")
    for fn, name in ((lambda: _gemini([{"text": prompt}], json_mode=False), "Gemini"), (lambda: _groq(prompt), "Groq")):
        try:
            return fn(), name
        except (LLMError, requests.RequestException):
            continue
    return base, "template (LLM unavailable)"
