"""
LLM rule extraction, checked against the official text and against the regex parser.

  python backend/llm_rules.py extract --n 80        # ask the LLM for rules (resumes if stopped)
  python backend/llm_rules.py sheet                 # write eval_sheet.csv for hand labelling (y/n)
  python backend/llm_rules.py score                 # precision / pooled recall / hallucinations

Hallucination guard: every LLM rule must quote the scheme text. The quote must really be in the
text, and any number in the rule must appear in that quote. Rules that fail are rejected.
Output goes to backend/eval/ (llm_raw.jsonl, eval_sheet.csv, results.json).
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import random
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import pandas as pd  # noqa: E402

import llm  # noqa: E402
import rules as R  # noqa: E402
from decision import describe  # noqa: E402
from evidence import ATTRIBUTES  # noqa: E402

OUT = os.path.join(HERE, "eval")
RAW = os.path.join(OUT, "llm_raw.jsonl")
SHEET = os.path.join(OUT, "eval_sheet.csv")
RESULTS = os.path.join(OUT, "results.json")

CATS = {"caste": ["SC", "ST", "OBC", "EWS", "General"], "gender": ["male", "female", "transgender"],
        "marital": ["married", "single", "widow"], "occupation": list(R.OCCUPATIONS), "state": R.STATES}

PROMPT = """You extract ELIGIBILITY RULES for an individual applicant from an Indian government scheme.
Return JSON: {"rules": [{"attribute": ..., "op": ..., "value": ..., "quote": "..."}]}
attribute: one of age, annual_income, gender, caste, state, bpl, disability, occupation, marital
op: "<=", ">=", "range" (value [lo, hi]), "in" (value a list), "==" (value true/false for bpl)
Allowed values: caste %s; gender %s; marital %s; occupation %s; state = full Indian state names.
annual_income in rupees as a number (1 lakh = 100000). disability = minimum percentage. age in years.
quote: copy the EXACT words from the text that state the rule (at most 25 words).
Only rules that MUST hold for the applicant. Skip preferences, quotas, documents and anything else.
If there is no such rule, return {"rules": []}.

SCHEME: %s
ELIGIBILITY TEXT:
%s"""


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(s).lower()).strip()


def _numbers(s: str) -> set:
    out = set()
    monthly = "month" in str(s).lower()
    for m in re.findall(r"\d[\d,]*(?:\.\d+)?", str(s)):
        n = float(m.replace(",", ""))
        out |= {n, n * 100000, n * 1000}            # "2.5 lakh" / "250 thousand" in the quote
        if monthly:
            out.add(n * 12)                          # "₹18,000 per month" -> 216,000 a year
    return out


def load():
    df = pd.read_csv(os.path.join(HERE, "data", "myscheme.csv"))
    return df, R.parse_all(df)


def regex_rules(sr):
    """The regex parser's rules from the eligibility text (not from the State column)."""
    return [{"attribute": c.attribute, "op": c.op, "value": list(c.value) if isinstance(c.value, tuple) else c.value,
             "quote": c.sentence} for g in sr.groups for c in g if c.source_field != "State"]


def sample(df, rls, n, seed=26):
    """Half from schemes where regex found a rule, half where it found none (where an LLM could help)."""
    pool = [i for i, sr in enumerate(rls) if not sr.for_organisations
            and isinstance(df.iloc[i]["Eligibility Criteria"], str) and len(df.iloc[i]["Eligibility Criteria"]) > 40]
    has = [i for i in pool if regex_rules(rls[i])]
    none = [i for i in pool if not regex_rules(rls[i])]
    rnd = random.Random(seed)
    return sorted(rnd.sample(has, min(n // 2, len(has))) + rnd.sample(none, min(n - n // 2, len(none))))


# ----------------------------------------------------------------------------- the guard
def check(rule: dict, text: str):
    """Returns (cleaned rule, None) or (None, reason it was rejected)."""
    a, op, v, q = rule.get("attribute"), rule.get("op"), rule.get("value"), str(rule.get("quote", ""))
    if a not in ATTRIBUTES:
        return None, f"unknown attribute {a!r}"
    if op not in ("<=", ">=", "range", "in", "=="):
        return None, f"unknown operator {op!r}"
    if not q.strip() or _norm(q) not in _norm(text):
        return None, "quote is not in the official text"
    try:
        if a in ("age", "annual_income", "disability"):
            nums = [float(x) for x in (v if op == "range" else [v])]
            if op == "range" and (len(nums) != 2 or nums[0] > nums[1]):
                return None, "bad range"
            if not all(any(abs(n - m) <= max(1, 0.01 * m) for m in _numbers(q)) for n in nums):
                return None, "number is not in the quote"
            v = nums if op == "range" else nums[0]
        elif a == "bpl":
            v = bool(v) if not isinstance(v, str) else v.lower() in ("true", "yes")
            op = "=="
        else:
            vals = v if isinstance(v, list) else [v]
            allowed = {x.lower(): x for x in CATS[a]}
            vals = [allowed.get(str(x).lower()) for x in vals]
            if not vals or None in vals:
                return None, "value outside the allowed list"
            v, op = vals, "in"
    except (TypeError, ValueError):
        return None, "value has the wrong type"
    return {"attribute": a, "op": op, "value": v, "quote": q.strip()}, None


def same(r1, r2):
    if r1["attribute"] != r2["attribute"]:
        return False
    if r1["attribute"] in ("age", "annual_income", "disability"):
        a = r1["value"] if isinstance(r1["value"], list) else [r1["value"]]
        b = r2["value"] if isinstance(r2["value"], list) else [r2["value"]]
        return r1["op"] == r2["op"] and len(a) == len(b) and all(abs(x - y) <= max(1, 0.01 * y) for x, y in zip(a, b))
    a = set(map(str, r1["value"] if isinstance(r1["value"], list) else [r1["value"]]))
    b = set(map(str, r2["value"] if isinstance(r2["value"], list) else [r2["value"]]))
    return bool(a & b)


def text_of(r):
    from rules import Criterion
    v = tuple(r["value"]) if r["op"] == "range" else r["value"]
    return describe(Criterion(r["attribute"], r["op"], v, r["quote"]))


# ---------------------------- steps
def ask(prompt):
    for name, fn in (("gemini", lambda: llm._gemini([{"text": prompt}])),
                     ("groq", lambda: llm._groq(prompt, json_mode=True))):
        if not llm.keys()[name]:
            continue
        try:
            return llm._json(fn()), name
        except (llm.LLMError, ValueError) as e:
            last = e
            if "rate limit" in str(e):
                time.sleep(30)
    raise llm.LLMError(str(locals().get("last", "no LLM key set")))


def extract(n, pause):
    os.makedirs(OUT, exist_ok=True)
    df, rls = load()
    done = set()
    if os.path.exists(RAW):
        with open(RAW, encoding="utf-8") as f:
            done = {json.loads(l)["id"] for l in f if l.strip()}
    ids = [i for i in sample(df, rls, n) if i not in done]
    print(f"{len(done)} already done, {len(ids)} to go")
    for k, i in enumerate(ids, 1):
        row = df.iloc[i]
        prompt = PROMPT % (CATS["caste"], CATS["gender"], CATS["marital"], CATS["occupation"],
                           row["Scheme Name"], str(row["Eligibility Criteria"])[:6000])
        t0 = time.time()
        try:
            out, model = ask(prompt)
        except llm.LLMError as e:
            print(f"  stopped at scheme {i}: {e}. Run the same command again later to continue.")
            return
        rec = {"id": int(i), "model": model, "seconds": round(time.time() - t0, 1),
               "rules": out.get("rules", []) if isinstance(out, dict) else []}
        with open(RAW, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(f"  [{k}/{len(ids)}] {row['Scheme Name'][:60]}: {len(rec['rules'])} rule(s) via {model}")
        time.sleep(pause)


def analyse():
    df, rls = load()
    with open(RAW, encoding="utf-8") as f:
        raw = [json.loads(l) for l in f if l.strip()]
    rows = []
    for rec in raw:
        i, text = rec["id"], str(df.iloc[rec["id"]]["Eligibility Criteria"])
        rx = regex_rules(rls[i])
        ok, bad = [], []
        for r in rec["rules"]:
            c, why = check(r, text) if isinstance(r, dict) else (None, "not an object")
            (ok.append(c) if c else bad.append({"rule": r, "reason": why}))
        rows.append({"id": i, "name": df.iloc[i]["Scheme Name"], "regex": rx, "llm": ok, "rejected": bad,
                     "agree": sum(any(same(a, b) for b in ok) for a in rx)})
    return rows


def sheet():
    rows = analyse()
    with open(SHEET, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["key", "scheme", "rule", "quote", "from_regex", "from_llm", "correct (y/n)"])
        for s in rows:
            cands = [(r, True, any(same(r, x) for x in s["llm"])) for r in s["regex"]]
            cands += [(r, False, True) for r in s["llm"] if not any(same(r, x) for x in s["regex"])]
            for j, (r, fr, fl) in enumerate(cands):
                w.writerow([f"{s['id']}-{j}", s["name"], text_of(r), r["quote"][:200], "yes" if fr else "", "yes" if fl else "", ""])
    print(f"Wrote {SHEET}. Open it in Excel, fill the last column with y or n, save as CSV, then run: score")


def score():
    rows = analyse()
    n_prop = sum(len(s["llm"]) + len(s["rejected"]) for s in rows)
    n_rej = sum(len(s["rejected"]) for s in rows)
    reasons = {}
    for s in rows:
        for b in s["rejected"]:
            reasons[b["reason"]] = reasons.get(b["reason"], 0) + 1
    cov_rx = sum(bool(s["regex"]) for s in rows)
    cov_hy = sum(bool(s["regex"] or s["llm"]) for s in rows)
    res = {"schemes": len(rows), "llm_rules_proposed": n_prop, "llm_rules_rejected_by_guard": n_rej,
           "rejected_share": round(n_rej / n_prop, 3) if n_prop else 0, "rejection_reasons": reasons,
           "regex_rules": sum(len(s["regex"]) for s in rows), "llm_rules_verified": sum(len(s["llm"]) for s in rows),
           "regex_rules_confirmed_by_llm": sum(s["agree"] for s in rows),
           "schemes_with_a_checkable_rule": {"regex": cov_rx, "regex_plus_llm": cov_hy}}
    if os.path.exists(SHEET):
        with open(SHEET, encoding="utf-8-sig") as f:
            lab = [r for r in csv.DictReader(f) if r["correct (y/n)"].strip().lower() in ("y", "n")]
        if lab:
            good = lambda r: r["correct (y/n)"].strip().lower() == "y"
            all_good = sum(good(r) for r in lab)

            def m(sel):
                picked = [r for r in lab if sel(r)]
                tp = sum(good(r) for r in picked)
                return {"rules": len(picked), "precision": round(tp / len(picked), 3) if picked else None,
                        "pooled_recall": round(tp / all_good, 3) if all_good else None}
            res["labelled"] = {"rows": len(lab), "schemes": len({r["key"].split("-")[0] for r in lab}),
                               "regex": m(lambda r: r["from_regex"] == "yes"),
                               "llm": m(lambda r: r["from_llm"] == "yes"),
                               "regex_plus_llm": m(lambda r: True),
                               "both_agree": m(lambda r: r["from_regex"] == "yes" and r["from_llm"] == "yes")}
    with open(RESULTS, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["extract", "sheet", "score"])
    ap.add_argument("--n", type=int, default=80, help="how many schemes to sample")
    ap.add_argument("--pause", type=float, default=4.0, help="seconds between LLM calls (free-tier limits)")
    a = ap.parse_args()
    {"extract": lambda: extract(a.n, a.pause), "sheet": sheet, "score": score}[a.step]()