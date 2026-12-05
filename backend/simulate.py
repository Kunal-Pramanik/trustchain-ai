"""
Learning lab: does learning from outcomes actually improve decisions? Measured, not claimed.

We use REAL schemes from the dataset whose parsed rules are about income (and age), and generate
synthetic applicants whose true income we know. Their documents are noisy in realistic ways:
  * self-declared income: 45% of applicants under-report by 15-45%
  * income certificate: 40% are stale (issued 3 years ago, income has grown since)
  * bank statement: available for 60%, total credits within ~8% of true income
The "official" decides with the TRUE values. TrustChain decides from the documents, then receives
the outcome + verified income, and updates trust. We compare against the same engine with learning
switched off, on the same applicants.
"""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd

from decision import evaluate, satisfies
from evidence import Fact
from learning import record_outcome
from trust import TrustStore


def pick_schemes(all_rules):
    out = []
    for sr in all_rules:
        if sr.for_organisations:
            continue
        attrs = {c.attribute for g in sr.groups for c in g}
        if "annual_income" in attrs and attrs <= {"annual_income", "age", "state"} and all(len(g) == 1 for g in sr.groups):
            inc = [c for g in sr.groups for c in g if c.attribute == "annual_income"]
            if inc[0].op == "<=" and 20000 <= inc[0].value <= 2e6:
                out.append(sr)
    return out


def make_applicant(rng, sr, today):
    inc_rule = next(c for g in sr.groups for c in g if c.attribute == "annual_income")
    true_income = float(inc_rule.value * np.exp(rng.normal(0.0, 0.45)))
    age_rules = [c for g in sr.groups for c in g if c.attribute == "age"]
    age = int(rng.integers(18, 70))
    if age_rules and rng.random() < 0.85:  # most applicants roughly fit the age band
        c = age_rules[0]
        lo, hi = (c.value if c.op == "range" else ((c.value, 80) if c.op == ">=" else (18, c.value)))
        age = int(rng.integers(lo, max(lo + 1, hi + 1)))
    st = [c for g in sr.groups for c in g if c.attribute == "state"]
    state = st[0].value[0] if st else "Gujarat"
    truth = {"annual_income": true_income, "age": age, "state": state}
    recent = (today - timedelta(days=60)).isoformat()
    old = (today - timedelta(days=3 * 365)).isoformat()
    tag = f"A{rng.integers(1e9)}"
    facts = [Fact("age", age, "aadhaar", f"{tag}-aadhaar", "line 4", f"DOB ... (age {age})", None, "regex", 0.98),
             Fact("state", state, "aadhaar", f"{tag}-aadhaar", "line 6", f"Address ... {state}", None, "regex", 0.9),
             Fact("age", age, "self_declared", f"{tag}-form", "field 'Age'", f"Age: {age}", recent, "form"),
             Fact("state", state, "self_declared", f"{tag}-form", "field 'State'", f"State: {state}", recent, "form")]
    under = rng.random() < 0.45
    sd = true_income * (rng.uniform(0.55, 0.85) if under else rng.normal(1.0, 0.04))
    facts.append(Fact("annual_income", round(sd, -2), "self_declared", f"{tag}-form", "field 'Income'",
                      f"Income: {sd:,.0f}", recent, "form"))
    if rng.random() < 0.85:
        stale = rng.random() < 0.40
        v = true_income * (rng.uniform(0.55, 0.85) if stale else rng.normal(1.0, 0.03))
        facts.append(Fact("annual_income", round(v, -2), "income_certificate", f"{tag}-income-cert", "line 7",
                          f"annual income Rs. {v:,.0f}", old if stale else recent, "regex", 0.95))
    if rng.random() < 0.60:
        v = true_income * rng.normal(1.0, 0.08)
        facts.append(Fact("annual_income", round(v, -2), "bank_statement", f"{tag}-bank", "line 5",
                          f"Total credits Rs {v:,.0f}", recent, "regex", 0.85))
    approved = all(any(satisfies(c, truth[c.attribute]) for c in g) for g in sr.groups)
    return facts, truth, approved, under


def run(all_rules, rounds=10, per_round=200, seed=7):
    """Each round: decide on a fresh batch of applicants with current trust, score against the real
    outcomes, then (learning arm only) feed back outcome + verified income and update trust."""
    rng = np.random.default_rng(seed)
    schemes = pick_schemes(all_rules)
    today = date.today()
    learn, frozen = TrustStore(), TrustStore()
    learn.snapshot("round 0")
    rows = []
    for r in range(1, rounds + 1):
        batch = []
        for _ in range(per_round):
            sr = schemes[int(rng.integers(len(schemes)))]
            batch.append((sr,) + make_applicant(rng, sr, today))
        for arm, T in (("with learning", learn), ("no learning", frozen)):
            ps, ys, unders = [], [], []
            decisions = []
            for sr, facts, truth, approved, under in batch:
                d = evaluate(sr, facts, T)
                ps.append(d["p_eligible"]); ys.append(float(approved)); unders.append(under)
                decisions.append(d)
            ps, ys, unders = np.array(ps), np.array(ys), np.array(unders)
            pred = ps >= 0.5
            rows.append({"round": r, "arm": arm,
                         "accuracy": float((pred == (ys == 1)).mean()),
                         "brier": float(((ps - ys) ** 2).mean()),
                         "false_approvals": float((pred & (ys == 0)).mean()),
                         "missed_eligible": float((~pred & (ys == 1)).mean()),
                         "accuracy_under_reporters": float((pred[unders] == (ys[unders] == 1)).mean())})
            if arm == "with learning":
                for (sr, facts, truth, approved, under), d in zip(batch, decisions):
                    record_outcome(T, sr, facts, d, approved, verified={"annual_income": truth["annual_income"]})
        learn.snapshot(f"round {r}")
    return pd.DataFrame(rows), pd.DataFrame(learn.history), len(schemes), learn
