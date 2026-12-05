"""
Learning from real outcomes + error attribution.

After a decision, the real result arrives (application approved / rejected), sometimes with the
value the official actually verified (e.g. "verified income = 3,05,000").

1. Compare: was the prediction right? Brier score = (p - outcome)^2 measures calibration.
2. Error attribution - which evidence caused the error?
   * If verified values are known: every fact is checked against them directly.
   * Otherwise: counterfactual "leave-one-out" - re-run the decision without each fact; a fact whose
     removal moves the prediction toward the real outcome is the one that misled us.
3. Update trust: sources that were right gain trust, sources that misled lose it (Beta update).
   Future decisions automatically weigh those sources differently.
"""
from __future__ import annotations

from decision import evaluate, satisfies
from evidence import Fact


def values_agree(attr, a, b) -> bool:
    if attr == "annual_income":
        return abs(float(a) - float(b)) <= 0.10 * max(abs(float(b)), 1)
    if attr in ("age", "disability"):
        return abs(float(a) - float(b)) <= 1
    if isinstance(a, list):
        return b in a
    return str(a).lower() == str(b).lower()


def record_outcome(trust, scheme_rules, facts: list[Fact], decision: dict, approved: bool,
                   verified: dict | None = None, apply: bool = True) -> dict:
    y = 1.0 if approved else 0.0
    p0 = decision["p_eligible"]
    predicted_eligible = p0 >= 0.5
    correct = predicted_eligible == approved
    used = {f["fact_id"] for f in decision["facts_used"]}
    fs = [f for f in facts if f.fact_id in used]
    before = {f.source_key(): trust.trust(f.source_key()) for f in fs}
    attribution, wrong_criteria, updates = [], [], {}

    def bump(key, c=0.0, w=0.0):
        u = updates.setdefault(key, [0.0, 0.0])
        u[0] += c
        u[1] += w

    if verified:
        # ---- direct check of every fact against the verified truth
        for f in fs:
            if f.attribute in verified:
                ok = values_agree(f.attribute, f.value, verified[f.attribute])
                bump(f.source_key(), c=1.0 if ok else 0.0, w=0.0 if ok else 1.0)
                attribution.append({"fact_id": f.fact_id, "source": f.source_type, "source_key": f.source_key(),
                                    "attribute": f.attribute, "claimed": f.value, "verified": verified[f.attribute],
                                    "verdict": "correct" if ok else "MISLEADING", "impact": None})
        for g in scheme_rules.groups:
            for c in g:
                if c.attribute in verified:
                    truth = satisfies(c, verified[c.attribute])
                    ev = next(e for gg in decision["groups"] for e in gg["criteria"]
                              if e["attribute"] == c.attribute and e["rule_source"]["sentence"] == c.sentence)
                    if (ev["p_met"] >= 0.5) != truth:
                        wrong_criteria.append({"rule": ev["rule"], "engine_p_met": ev["p_met"], "truth": truth})
    else:
        # ---- counterfactual leave-one-out: which fact pushed us away from the real outcome?
        base_err = abs(y - p0)
        impacts = []
        for f in fs:
            p_wo = evaluate(scheme_rules, [x for x in facts if x.fact_id != f.fact_id], trust)["p_eligible"]
            impacts.append((f, base_err - abs(y - p_wo), p_wo))  # >0: removing it helps -> it misled
        top = max((i for _, i, _ in impacts), default=0.0)
        bad_cut = max(0.05, 0.3 * top)   # only facts with a real effect are blamed, not tiny contributors
        total_bad = sum(i for _, i, _ in impacts if i >= bad_cut) or 1.0
        total_good = sum(-i for _, i, _ in impacts if i <= -0.05) or 1.0
        for f, imp, p_wo in sorted(impacts, key=lambda t: -t[1]):
            verdict = ("MISLEADING" if imp >= bad_cut else "supported truth" if imp <= -0.05
                       else "minor effect" if abs(imp) > 0.01 else "no effect")
            if not correct:  # only learn from errors when we have no verified values
                if verdict == "MISLEADING":
                    bump(f.source_key(), w=imp / total_bad)
                elif verdict == "supported truth":
                    bump(f.source_key(), c=(-imp) / total_good)
            attribution.append({"fact_id": f.fact_id, "source": f.source_type, "source_key": f.source_key(),
                                "attribute": f.attribute, "claimed": f.value, "verified": None, "verdict": verdict,
                                "impact": round(imp, 4), "p_without_this_fact": round(p_wo, 4)})
    if apply:
        for k, (c, w) in updates.items():
            trust.update(k, c, w)
    after = {k: trust.trust(k) for k in before}
    return {
        "decision_id": decision["decision_id"],
        "scheme": decision["scheme"]["name"],
        "predicted_p_eligible": p0,
        "predicted": "eligible" if predicted_eligible else "not eligible",
        "actual": "approved" if approved else "rejected",
        "prediction_correct": correct,
        "brier": round((p0 - y) ** 2, 4),
        "method": "verified values" if verified else "counterfactual leave-one-out",
        "verified_values": verified or {},
        "attribution": attribution,
        "wrong_criteria": wrong_criteria,
        "trust_updates": {k: {"before": round(before.get(k, trust.trust(k)), 4), "after": round(after.get(k, trust.trust(k)), 4),
                              "correct_added": round(c, 3), "wrong_added": round(w, 3)} for k, (c, w) in updates.items()},
    }
