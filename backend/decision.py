"""
Decision engine: for one citizen and one scheme, decide eligibility WITH an evidence trail.

For every rule of the scheme:
  1. collect the facts about that attribute (each with provenance)
  2. weight each fact:  w = trust(source) x extraction_confidence
  3. each fact "votes" whether the rule is met; P(rule met) = weighted share of yes-votes,
     shrunk toward 0.5 when evidence is thin (a pseudo-weight K), and toward 0.5 by how sure we
     are that we parsed the rule correctly
  4. flag CONFLICTS (sources disagree) and MISSING information (no source at all)
Rules joined by "or" take the best option; independent rules multiply.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import numpy as np

from evidence import ATTRIBUTES, DOCS_FOR, DOC_TYPES, Fact
from rules import SchemeRules, Criterion

K_PSEUDO = 0.3          # how much "unknown" weight a rule starts with
ELIGIBLE_AT = 0.70
NOT_ELIGIBLE_AT = 0.30
NUMERIC_CONFLICT = 0.15  # numeric sources disagreeing by more than 15% = conflict
ENGINE_VERSION = "trustchain-1.0"


def _fmt(attr, v):
    if attr == "annual_income" and isinstance(v, (int, float)):
        return f"₹{v:,.0f}"
    if isinstance(v, list):
        return ", ".join(map(str, v))
    return str(v)


def describe(c: Criterion) -> str:
    name = ATTRIBUTES.get(c.attribute, c.attribute)
    if c.op == "range":
        return f"{name} between {c.value[0]} and {c.value[1]}"
    sym = {"<=": "at most", ">=": "at least", "==": "is", "in": "is one of"}[c.op]
    return f"{name} {sym} {_fmt(c.attribute, c.value)}"


def satisfies(c: Criterion, v) -> bool:
    try:
        if c.op == "<=":
            return float(v) <= c.value
        if c.op == ">=":
            return float(v) >= c.value
        if c.op == "range":
            return c.value[0] <= float(v) <= c.value[1]
        if c.op == "in":
            vals = v if isinstance(v, list) else [v]
            return any(x in c.value for x in vals)
        if c.op == "==":
            return v == c.value
    except (TypeError, ValueError):
        return False
    return False


def attribute_conflicts(facts: list[Fact], trust) -> list[dict]:
    """Sources that disagree about the same attribute."""
    out = []
    by_attr: dict = {}
    for f in facts:
        by_attr.setdefault(f.attribute, []).append(f)
    for attr, fs in by_attr.items():
        if len(fs) < 2:
            continue
        nums = [f for f in fs if isinstance(f.value, (int, float)) and not isinstance(f.value, bool)]
        if attr in ("annual_income", "age", "disability") and len(nums) >= 2:
            lo, hi = min(nums, key=lambda f: f.value), max(nums, key=lambda f: f.value)
            spread = (hi.value - lo.value) / max(abs(lo.value), 1)
            if (attr == "age" and hi.value - lo.value >= 1) or (attr != "age" and spread > NUMERIC_CONFLICT):
                srt = sorted(nums, key=lambda f: f.value)
                out.append({"attribute": attr, "kind": "numeric", "spread": round(spread, 3),
                            "facts": [f.fact_id for f in srt],
                            "summary": f"{ATTRIBUTES[attr]}: " + " vs ".join(
                                f"{DOC_TYPES[f.source_type]['label']}{' (stale)' if f.is_stale() else ''} says {_fmt(attr, f.value)}"
                                for f in srt)})
        else:
            vals = {}
            for f in fs:
                vals.setdefault(str(f.value), f)
            if len(vals) > 1:
                items = list(vals.values())
                out.append({"attribute": attr, "kind": "categorical", "facts": [f.fact_id for f in items],
                            "summary": f"{ATTRIBUTES.get(attr, attr)}: " + " vs ".join(
                                f"{DOC_TYPES[f.source_type]['label']} says {_fmt(attr, f.value)}" for f in items)})
    return out


def evaluate_criterion(c: Criterion, facts: list[Fact], trust) -> dict:
    rel = [f for f in facts if f.attribute == c.attribute]
    votes = []
    for f in rel:
        w = trust.trust(f.source_key()) * f.extraction_confidence
        votes.append({"fact_id": f.fact_id, "source": f.source_type, "source_key": f.source_key(),
                      "value": f.value, "weight": round(w, 4), "says_met": satisfies(c, f.value)})
    W = sum(v["weight"] for v in votes)
    yes = sum(v["weight"] for v in votes if v["says_met"])
    p_raw = (yes + 0.5 * K_PSEUDO) / (W + K_PSEUDO)
    p = c.parse_confidence * p_raw + (1 - c.parse_confidence) * 0.5
    status = "missing" if not votes else (
        "conflict" if len({v["says_met"] for v in votes}) > 1 else ("met" if votes[0]["says_met"] else "not_met"))
    return {"attribute": c.attribute, "rule": describe(c), "op": c.op, "threshold": c.value,
            "rule_source": {"field": c.source_field, "sentence": c.sentence}, "parse_confidence": c.parse_confidence,
            "votes": votes, "p_met": round(float(p), 4), "status": status}


def evaluate(scheme: SchemeRules, facts: list[Fact], trust, scheme_meta: dict | None = None,
             case_id: str | None = None) -> dict:
    groups = []
    p = 1.0
    for g in scheme.groups:
        evs = [evaluate_criterion(c, facts, trust) for c in g]
        gp = max(e["p_met"] for e in evs)  # OR inside a group
        groups.append({"logic": "OR" if len(g) > 1 else "SINGLE", "criteria": evs, "p_met": gp})
        p *= gp
    if not scheme.groups:
        p = 0.5  # no checkable rule: cannot decide automatically
    used_attrs = {c.attribute for g in scheme.groups for c in g}
    conflicts = [c for c in attribute_conflicts(facts, trust) if c["attribute"] in used_attrs]
    missing = sorted({e["attribute"] for g in groups for e in g["criteria"] if e["status"] == "missing"})
    decisive = [c for g in groups for c in g["criteria"] if c["status"] == "conflict"]
    # rules whose only evidence is the citizen's own word: an official would ask for a document
    unverified = sorted({c["attribute"] for g in groups for c in g["criteria"]
                         if c["votes"] and all(v["source"] == "self_declared" for v in c["votes"])})
    # coverage: how much of the official eligibility text we could check automatically
    n_text = sum(1 for g in scheme.groups if any(c.source_field != "State" for c in g))
    coverage = n_text / (n_text + len(scheme.manual_checks)) if (n_text + len(scheme.manual_checks)) else 0.0
    low_coverage = n_text == 0 or coverage < 0.5
    if p >= ELIGIBLE_AT and not missing and not decisive and not unverified and not low_coverage:
        label = "ELIGIBLE"
    elif p <= NOT_ELIGIBLE_AT and not missing:
        label = "NOT ELIGIBLE"
    else:
        label = "NEEDS REVIEW"
    reasons = []
    if missing:
        reasons.append("Missing information: " + ", ".join(
            f"{ATTRIBUTES[a]} (provide: {', '.join(DOC_TYPES[d]['label'] for d in DOCS_FOR[a]) or 'details'})" for a in missing))
    if unverified:
        reasons.append("Only self-declared, needs a document: " + ", ".join(
            f"{ATTRIBUTES[a]} (provide: {', '.join(DOC_TYPES[d]['label'] for d in DOCS_FOR[a]) or 'details'})" for a in unverified))
    for d in decisive:
        reasons.append(f"Sources disagree on whether '{d['rule']}' is met")
    if n_text == 0:
        reasons.append("No automatically checkable rule in the official eligibility text")
    elif low_coverage:
        reasons.append(f"Only {n_text} of {n_text + len(scheme.manual_checks)} conditions could be checked automatically")
    if scheme.manual_checks:
        reasons.append(f"{len(scheme.manual_checks)} condition(s) need manual verification")
    used_keys = sorted({v["source_key"] for g in groups for c in g["criteria"] for v in c["votes"]})
    return {
        "decision_id": "D-" + uuid.uuid4().hex[:10],
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "engine_version": ENGINE_VERSION,
        "case_id": case_id,
        "scheme": {"id": int(scheme.scheme_id), "name": scheme.name, **(scheme_meta or {})},
        "decision": label,
        "p_eligible": round(float(p), 4),
        "confidence": round(float(max(p, 1 - p)), 4),
        "coverage": round(coverage, 3),
        "groups": groups,
        "conflicts": conflicts,
        "missing_information": missing,
        "unverified_attributes": unverified,
        "manual_checks": scheme.manual_checks,
        "reasons": reasons,
        "facts_used": [f.to_dict() for f in facts if f.attribute in used_attrs],
        "trust_snapshot": {k: round(trust.trust(k), 4) for k in used_keys},
    }


def candidate_state(facts: list[Fact], trust):
    """Best guess of the citizen's state: trust-weighted vote over state facts."""
    score = {}
    for f in facts:
        if f.attribute == "state":
            score[f.value] = score.get(f.value, 0) + trust.trust(f.source_key()) * f.extraction_confidence
    return max(score, key=score.get) if score else None


def screen_all(all_rules: list[SchemeRules], df, facts: list[Fact], trust, need_query: str = "",
               vectorizer=None, matrix=None, case_id=None):
    """Evaluate every scheme in India this citizen could apply for. Returns sorted decisions."""
    state = candidate_state(facts, trust)
    rel = np.zeros(len(df))
    if need_query.strip() and vectorizer is not None:
        q = vectorizer.transform([need_query])
        rel = (matrix @ q.T).toarray().ravel()
    out = []
    for sr in all_rules:
        if sr.for_organisations:
            continue
        st = [c for g in sr.groups for c in g if c.attribute == "state" and c.source_field == "State"]
        if st and state and state not in st[0].value:
            continue  # another state's scheme: skip without spending time
        row = df.iloc[sr.scheme_id]
        meta = {"level": row["Level"], "category": row["Category"], "benefits": str(row["Benefits"])[:400]}
        d = evaluate(sr, facts, trust, meta, case_id)
        d["relevance"] = float(rel[sr.scheme_id])
        out.append(d)
    order = {"ELIGIBLE": 0, "NEEDS REVIEW": 1, "NOT ELIGIBLE": 2}
    out.sort(key=lambda d: (order[d["decision"]], -(d["p_eligible"] * (0.25 + d["coverage"]) * (0.15 + d["relevance"]))))
    return out
