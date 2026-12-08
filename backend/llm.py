from __future__ import annotations

import base64
import json
import os
import re
import time 

import requests

from evidence import ATTRIBUTES, DOC_TYPES, Fact

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

TIMEOUT = 30
CACHE_SECONDS = 6 * 3600
_models = {"gemini": ([], 0.0), "groq": ([], 0.0)}


def keys():
    return {"gemini": os.getenv("GEMINI_API_KEY", ""), "groq": os.getenv("GROQ_API_KEY", "")}


class LLMError(RuntimeError):
    pass


# ---------------- automatic model choice
def _version(name: str) -> float:
    m = re.search(r"(\d+(?:\.\d+)?)", name)
    return float(m.group(1)) if m else 0.0


def _gemini_models(refresh=False) -> list[str]:
    """Every model this key can use for text, best first: Flash (fast, free), stable before preview, newest first."""
    found, at = _models["gemini"]
    if found and not refresh and time.time() - at < CACHE_SECONDS:
        return found
    names = []
    try:
        r = requests.get("https://generativelanguage.googleapis.com/v1beta/models",
                         headers={"x-goog-api-key": keys()["gemini"]}, params={"pageSize": 1000}, timeout=15)
        for m in r.json().get("models", []) if r.ok else []:
            n = m.get("name", "").replace("models/", "")
            if "generateContent" not in m.get("supportedGenerationMethods", []) or "gemini" not in n:
                continue
            if any(x in n for x in ("image", "tts", "audio", "live", "embedding", "robotics", "computer-use")):
                continue
            names.append(n)
    except (requests.RequestException, ValueError):
        pass
    names.sort(key=lambda n: ("flash" not in n, "latest" not in n, "preview" in n or "exp" in n,
                              "lite" in n, -_version(n.replace("gemini-", ""))))
    forced = [os.getenv("GEMINI_MODEL")] if os.getenv("GEMINI_MODEL") else []
    found = forced + [n for n in names if n not in forced] or ["gemini-flash-latest", "gemini-2.5-flash"]
    _models["gemini"] = (found, time.time())
    return found


def _groq_models(refresh=False) -> list[str]:
    """Every active chat model on this Groq key, largest first."""
    found, at = _models["groq"]
    if found and not refresh and time.time() - at < CACHE_SECONDS:
        return found
    ids = []
    try:
        r = requests.get("https://api.groq.com/openai/v1/models",
                         headers={"Authorization": f"Bearer {keys()['groq']}"}, timeout=15)
        for m in r.json().get("data", []) if r.ok else []:
            i = m.get("id", "")
            if m.get("active") is False or any(x in i for x in (
                    "whisper", "guard", "tts", "playai", "orpheus", "compound", "distil", "safeguard")):
                continue
            ids.append(i)
    except (requests.RequestException, ValueError):
        pass

    def size(i):
        m = re.search(r"(\d+)b\b", i)
        return int(m.group(1)) if m else 0
    ids.sort(key=lambda i: -size(i))
    forced = [os.getenv("GROQ_MODEL")] if os.getenv("GROQ_MODEL") else []
    found = forced + [i for i in ids if i not in forced]
    _models["groq"] = (found, time.time())
    return found

def _promote(kind, model):
    """A model that answered goes to the front of the list, so the next call tries it first."""
    found, at = _models[kind]
    if model in found:
        _models[kind] = ([model] + [m for m in found if m != model], at)


def _demote(kind, model):
    """A model that failed or timed out goes to the back of the list."""
    found, at = _models[kind]
    if model in found:
        _models[kind] = ([m for m in found if m != model] + [model], at)

# ----- raw calls-------
def _gemini(parts: list, json_mode=True, _retry=True) -> str:
    key = keys()["gemini"]
    if not key:
        raise LLMError("GEMINI_API_KEY not set")
    last = None
    for model in _gemini_models()[:6]:
        cfg = {"temperature": 0}
        if json_mode:
            cfg["responseMimeType"] = "application/json"
        # newer Flash models think a lot by default, which makes calls slow: keep thinking low
        cfg["thinkingConfig"] = {"thinkingBudget": 0} if "2.5" in model else {"thinkingLevel": "low"}
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        for attempt in (cfg, {k: v for k, v in cfg.items() if k != "thinkingConfig"}):
            try:
                r = requests.post(url, headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                                  json={"contents": [{"parts": parts}], "generationConfig": attempt}, timeout=TIMEOUT)
            except requests.Timeout:
                last = f"{model} timed out"
                _demote("gemini", model)
                break
            if r.status_code == 400 and "thinking" in r.text.lower():
                continue  # this model does not take that thinking setting: retry without it
            break
        else:
            continue
        if last and last.startswith(model):
            continue
        if r.status_code in (400, 403, 404):
            last = f"{model}: {r.status_code} {r.text[:150]}"
            _demote("gemini", model)
            continue
        if r.status_code == 429:
            raise LLMError("Gemini free-tier rate limit reached; try again in a minute")
        if not r.ok:
            last = f"{model}: {r.status_code} {r.text[:150]}"
            continue
        try:
            out = r.json()["candidates"][0]["content"]["parts"]
            _promote("gemini", model)
            return "".join(p.get("text", "") for p in out if not p.get("thought"))
        except (KeyError, IndexError):
            last = f"{model}: unexpected response {r.text[:150]}"
    if _retry:  # the model list may be out of date: fetch it again once
        _gemini_models(refresh=True)
        return _gemini(parts, json_mode, _retry=False)
    raise LLMError(last or "Gemini unavailable")


def _groq(prompt: str, json_mode=False, _retry=True) -> str:
    key = keys()["groq"]
    if not key:
        raise LLMError("GROQ_API_KEY not set")
    last = None
    for model in _groq_models()[:5]:
        body = {"model": model, "temperature": 0, "messages": [{"role": "user", "content": prompt}]}
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        try:
            r = requests.post("https://api.groq.com/openai/v1/chat/completions",
                              headers={"Authorization": f"Bearer {key}"}, json=body, timeout=TIMEOUT)
        except requests.Timeout:
            last = f"{model} timed out"
            _demote("groq", model)
            continue
        if r.status_code == 429:
            raise LLMError("Groq free-tier rate limit reached; try again in a minute")
        if not r.ok:  # retired model, or it does not support JSON mode: try the next one
            last = f"{model}: {r.status_code} {r.text[:150]}"
            _demote("groq", model)
            continue
        _promote("groq", model)
        return r.json()["choices"][0]["message"]["content"]
    if _retry:
        _groq_models(refresh=True)
        return _groq(prompt, json_mode, _retry=False)
    raise LLMError(last or "Groq unavailable")

def _json(text: str):
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M)
    return json.loads(text)


# ------ document reading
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


# -------- explanations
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
