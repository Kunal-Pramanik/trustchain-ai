from __future__ import annotations

import glob
import json
import os
import sys
from dataclasses import fields as dc_fields
from functools import lru_cache

import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sklearn.feature_extraction.text import TfidfVectorizer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import agent as A  # noqa: E402
import decision as D  # noqa: E402
import evidence as E  # noqa: E402
import learning as L  # noqa: E402
import llm  # noqa: E402
import rules as R  # noqa: E402
import simulate as S  # noqa: E402
from ledger import Ledger  # noqa: E402
from trust import TrustStore  # noqa: E402

STATE = os.path.join(HERE, "state")
os.makedirs(STATE, exist_ok=True)
FRONTEND = os.path.join(os.path.dirname(HERE), "frontend")

# ----------------------------------------------------------------------------- load once at startup
DF = pd.read_csv(os.path.join(HERE, "data", "myscheme.csv"))
RULES = R.parse_all(DF)
VEC = TfidfVectorizer(stop_words="english", max_features=40000, sublinear_tf=True)
MAT = VEC.fit_transform(DF["combined_text"].fillna(""))
TRUST = TrustStore(os.path.join(STATE, "trust.json"))
LEDGER = Ledger(os.path.join(STATE, "ledger.jsonl"))
PERSONAS = json.load(open(os.path.join(HERE, "samples", "personas.json"), encoding="utf-8"))
FACT_FIELDS = {f.name for f in dc_fields(E.Fact)}

app = FastAPI(title="TrustChain AI", version="1.0",
              description="Self-auditing eligibility decisions for 4,644 Indian government schemes")
# The Vercel frontend calls this API from another domain, so cross-origin requests must be allowed.
# Set ALLOWED_ORIGINS on Render (comma-separated, e.g. https://trustchain-ai.vercel.app) to lock it down.
_origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=_origins, allow_methods=["*"], allow_headers=["*"])


def to_fact(d: dict) -> E.Fact:
    return E.Fact(**{k: v for k, v in d.items() if k in FACT_FIELDS})


def fact_json(f: E.Fact) -> dict:
    d = f.to_dict()
    d["stale"] = f.is_stale()
    d["source_label"] = E.DOC_TYPES[f.source_type]["label"]
    d["attribute_label"] = E.ATTRIBUTES.get(f.attribute, f.attribute)
    d["weight"] = round(TRUST.trust(f.source_key()) * f.extraction_confidence, 3)
    return d


# ----------------------------------------------------------------------------- request models
class FactsIn(BaseModel):
    form: dict = {}
    docs: dict = {}            # name -> text
    extra_facts: list = []     # facts from uploaded files


class ScreenIn(BaseModel):
    facts: list
    need: str = ""
    case_id: str | None = None


class DecisionIn(BaseModel):
    scheme_id: int
    facts: list
    case_id: str | None = None


class IssueIn(BaseModel):
    scheme_id: int
    facts: list
    case_id: str | None = None


class OutcomeIn(BaseModel):
    decision_id: str
    approved: bool
    verified: dict = {}


class LabIn(BaseModel):
    rounds: int = 10
    per_round: int = 200
    seed: int = 7


class ExplainIn(BaseModel):
    decision: dict
    language: str = "English"



class AgentIn(BaseModel):
    question: str
    facts: list
    need: str = ""
    language: str = "English"
    case_id: str | None = None

# ----------------------------------------------------------------------------- meta
@app.api_route("/api/health", methods=["GET", "HEAD"])
def health():
    return {"ok": True, "schemes": len(DF)}


@app.get("/api/meta")
def meta():
    n_text = sum(1 for r in RULES if any(c.source_field != "State" for g in r.groups for c in g))
    k = llm.keys()
    return {
        "schemes": len(DF), "central": int((DF.Level == "Central").sum()), "state": int((DF.Level == "State").sum()),
        "with_rules": n_text, "rules": sum(1 for r in RULES for g in r.groups for c in g),
        "organisation_only": sum(r.for_organisations for r in RULES),
        "states": R.STATES, "occupations": list(R.OCCUPATIONS), "attributes": E.ATTRIBUTES,
        "doc_types": {k_: v["label"] for k_, v in E.DOC_TYPES.items()},
        "ai": {"gemini": bool(k["gemini"]), "groq": bool(k["groq"])},
    }

@app.get("/api/models")
def models():
    return {"gemini": llm._gemini_models()[:6], "groq": llm._groq_models()[:5]}

@app.get("/api/personas")
def personas():
    out = []
    for name, p in PERSONAS.items():
        docs = {os.path.basename(f): open(f, encoding="utf-8").read()
                for f in sorted(glob.glob(os.path.join(HERE, "samples", p["folder"], "*.txt")))}
        out.append({"name": name, "form": p["form"], "need": p["need"], "docs": docs})
    return out


# ----------------------------------------------------------------------------- evidence
@app.post("/api/facts")
def facts(body: FactsIn):
    fs = E.facts_from_form(body.form)
    for name, text in body.docs.items():
        fs += E.facts_from_text(text, name)
    fs += [to_fact(x) for x in body.extra_facts]
    conflicts = D.attribute_conflicts(fs, TRUST)
    proven = {f.attribute for f in fs if f.source_type != "self_declared"}
    weak = [a for a in E.ATTRIBUTES if a not in proven and any(f.attribute == a for f in fs)]
    return {"facts": [fact_json(f) for f in fs], "conflicts": conflicts,
            "self_declared_only": [{"attribute": a, "label": E.ATTRIBUTES[a],
                                    "provide": [E.DOC_TYPES[d]["label"] for d in E.DOCS_FOR[a]]} for a in weak],
            "profile": build_profile(fs, conflicts)}


def build_profile(fs, conflicts):
    """One row per attribute: the best-supported value and how well it is proven."""
    conflict_attrs = {c["attribute"]: c["summary"] for c in conflicts}
    rows = []
    for a, label in E.ATTRIBUTES.items():
        mine = [f for f in fs if f.attribute == a]
        score = {}
        for f in mine:
            score[json.dumps(f.value, default=str)] = score.get(json.dumps(f.value, default=str), 0) + \
                TRUST.trust(f.source_key()) * f.extraction_confidence
        best = json.loads(max(score, key=score.get)) if score else None
        docs = [f for f in mine if f.source_type != "self_declared"]
        fresh = [f for f in docs if not f.is_stale()]
        status = ("missing" if not mine else "conflict" if a in conflict_attrs
                  else "verified" if fresh else "old_document" if docs else "self_declared")
        provide = [E.DOC_TYPES[d]["label"] for d in E.DOCS_FOR[a]]
        if a == "occupation":  # the right proof depends on the occupation itself
            provide = {"farmer": ["Land record (7/12, khatauni)"], "student": ["Student ID / bonafide certificate"]}.get(
                best, ["An occupation or work certificate (e.g. labour card, artisan card)"])
        if (a == "marital" and best != "widow") or (a == "bpl" and best is False) or (a == "disability" and not best):
            provide = []  # nothing to prove when the person does not claim the status
        if status == "old_document":
            provide = ["a recent " + x[0].lower() + x[1:] for x in provide]
        rows.append({"attribute": a, "label": label, "value": best, "status": status,
                     "sources": sorted({E.DOC_TYPES[f.source_type]["label"] + (" (old)" if f.is_stale() else "") for f in mine}),
                     "conflict": conflict_attrs.get(a),
                     "provide": provide if status != "verified" else []})
    return rows


@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    data = await file.read()
    name = file.filename or "upload"
    try:
        if name.lower().endswith(".txt"):
            fs = E.facts_from_text(data.decode("utf-8", "ignore"), name)
        elif name.lower().endswith(".pdf"):
            fs, text = E.facts_from_pdf(data, name)
            if not fs:
                fs = llm.extract_facts_llm(data, "application/pdf", name, text=text if text.strip() else None)
        else:
            fs = llm.extract_facts_llm(data, file.content_type or "image/jpeg", name)
    except llm.LLMError as e:
        raise HTTPException(400, f"Could not read {name}: {e}. Add a GEMINI_API_KEY to read photos and scans.")
    except Exception as e:
        raise HTTPException(400, f"Could not read {name}: {e}")
    if not fs:
        raise HTTPException(422, f"No facts found in {name}. Check that it is one of the supported documents.")
    return {"facts": [fact_json(f) for f in fs]}


# ----------------------------------------------------------------------------- decisions
@app.post("/api/screen")
def screen(body: ScreenIn):
    fs = [to_fact(x) for x in body.facts]
    res = D.screen_all(RULES, DF, fs, TRUST, body.need, VEC, MAT, case_id=body.case_id)
    compact = [{"scheme_id": d["scheme"]["id"], "name": d["scheme"]["name"], "level": d["scheme"]["level"],
                "decision": d["decision"], "p": d["p_eligible"], "coverage": d["coverage"],
                "conflict": any(c["status"] == "conflict" for g in d["groups"] for c in g["criteria"]),
                "missing": d["missing_information"], "unverified": d["unverified_attributes"],
                "relevance": round(d["relevance"], 4)} for d in res]
    counts = pd.Series([d["decision"] for d in res]).value_counts().to_dict()
    return {"state": D.candidate_state(fs, TRUST), "count": len(res), "counts": counts, "decisions": compact}


class ChecklistIn(BaseModel):
    facts: list


@app.post("/api/checklist")
def checklist(body: ChecklistIn):
    """Which documents matter for THIS person: how many of the schemes open to them check each
    attribute, mapped to the documents that prove it, and whether they have uploaded one."""
    fs = [to_fact(x) for x in body.facts]
    state = D.candidate_state(fs, TRUST)
    usage, n = {}, 0
    for sr in RULES:
        if sr.for_organisations:
            continue
        st = [c for g in sr.groups for c in g if c.attribute == "state" and c.source_field == "State"]
        if st and state and state not in st[0].value:
            continue
        n += 1
        for a in {c.attribute for g in sr.groups for c in g if c.source_field != "State"}:
            usage[a] = usage.get(a, 0) + 1
    have = {f.source_type for f in fs}
    docs = {}
    for a, cnt in usage.items():
        for d in E.DOCS_FOR.get(a, []):
            x = docs.setdefault(d, {"doc_type": d, "label": E.DOC_TYPES[d]["label"], "proves": [], "schemes": 0,
                                    "have": d in have})
            x["proves"].append(E.ATTRIBUTES[a])
            x["schemes"] = max(x["schemes"], cnt)
    return {"state": state, "schemes_open": n,
            "documents": sorted(docs.values(), key=lambda x: (x["have"], -x["schemes"]))}


class AppsIn(BaseModel):
    ids: list


@app.post("/api/applications")
def applications(body: AppsIn):
    """Status of a citizen's applications, read from the audit trail."""
    out = {}
    for did in body.ids:
        rec = LEDGER.find(did)
        if not rec:
            out[did] = {"status": "not_found"}
            continue
        oc = next((r for r in LEDGER.records if r["type"] == "outcome" and r["payload"].get("decision_id") == did), None)
        out[did] = {"status": ("approved" if oc["payload"]["actual"] == "approved" else "rejected") if oc else "recorded",
                    "seq": rec["seq"], "hash": rec["hash"], "outcome_seq": oc["seq"] if oc else None}
    return out


@app.post("/api/decision")
def decision(body: DecisionIn):
    if not 0 <= body.scheme_id < len(RULES):
        raise HTTPException(404, "Unknown scheme")
    fs = [to_fact(x) for x in body.facts]
    row = DF.iloc[body.scheme_id]
    meta_ = {"level": row["Level"], "category": row["Category"], "benefits": str(row["Benefits"])[:600],
             "application": str(row["Application Process"])[:1500] if isinstance(row["Application Process"], str) else ""}
    return D.evaluate(RULES[body.scheme_id], fs, TRUST, meta_, body.case_id)


@app.post("/api/explain")
def explain(body: ExplainIn):
    text, how = llm.explain(body.decision, body.language)
    return {"text": text, "method": how}

@app.post("/api/agent")
def ask_agent(body: AgentIn):
    q = body.question.strip()
    if not 3 <= len(q) <= 500:
        raise HTTPException(400, "Please ask a question of 3 to 500 characters")
    if not body.facts:
        raise HTTPException(400, "Fill in your profile first, so the agent has something to work with")
    if A.rate_limited():
        raise HTTPException(429, "The assistant is busy (free API limit). Please try again in a few minutes.")
    fs = [to_fact(x) for x in body.facts]
    conflicts = D.attribute_conflicts(fs, TRUST)
    ctx = {"rules": RULES, "df": DF, "vec": VEC, "mat": MAT, "trust": TRUST, "facts": fs, "need": body.need,
           "case_id": body.case_id, "profile": build_profile(fs, conflicts), "conflicts": conflicts}
    res = A.run(ctx, q, body.language)
    payload = {k: res[k] for k in ("question", "language", "mode", "answer", "removed", "check", "steps", "usage")}
    payload["case_id"] = body.case_id
    rec = LEDGER.append("agent", json.loads(json.dumps(payload, default=str)))
    return {**res, "seq": rec["seq"], "hash": rec["hash"]}


# ------ audit ledger
@app.post("/api/issue")
def issue(body: IssueIn):
    """The decision is re-computed here on the server (never accepted from the browser) and then
    written to the hash-chained audit trail."""
    d = decision(DecisionIn(scheme_id=body.scheme_id, facts=body.facts, case_id=body.case_id))
    rec = LEDGER.append("decision", json.loads(json.dumps(d, default=str)))
    return {"seq": rec["seq"], "hash": rec["hash"], "prev_hash": rec["prev_hash"], "decision": d}


def _summary(r):
    p = r["payload"]
    if r["type"] == "agent":
        c = p.get("check", {})
        return {"subject": "Case agent: " + p.get("question", "")[:80],
                "summary": f"{len(p.get('steps', []))} tool call(s) · {c.get('verified', 0)} of {c.get('claims', 0)} "
                           f"claims verified · {c.get('removed', 0)} removed", "decision_id": None}    
    if r["type"] == "decision":
        return {"subject": p["scheme"]["name"], "summary": f"{p['decision']} · P(eligible) {p['p_eligible']:.0%}",
                "decision_id": p["decision_id"]}
    return {"subject": p.get("scheme", ""), "summary": f"Outcome: {p.get('actual')} · prediction "
                                                     f"{'correct' if p.get('prediction_correct') else 'wrong'}",
            "decision_id": p.get("decision_id")}


@app.get("/api/ledger")
def ledger():
    return [{"seq": r["seq"], "type": r["type"], "ts": r["ts"], "hash": r["hash"], "prev_hash": r["prev_hash"],
             **_summary(r)} for r in LEDGER.records]


@app.get("/api/ledger-export")
def ledger_export():
    return LEDGER.records


@app.get("/api/ledger/{seq}")
def ledger_record(seq: int):
    if not 0 <= seq < len(LEDGER.records):
        raise HTTPException(404, "No such record")
    return LEDGER.records[seq]


@app.get("/api/verify")
def verify():
    ok, bad, msg = LEDGER.verify()
    return {"ok": ok, "first_bad": bad, "message": msg}


@app.post("/api/tamper-test")
def tamper_test(seq: int = 0):
    """Edits a COPY of the ledger and shows that verification catches it. The real ledger is untouched."""
    from copy import deepcopy
    if not LEDGER.records:
        raise HTTPException(400, "The audit trail is empty")
    seq = min(max(seq, 0), len(LEDGER.records) - 1)
    recs = deepcopy(LEDGER.records)
    p = recs[seq]["payload"]
    before = p.get("decision") or p.get("actual")
    if recs[seq]["type"] == "agent":
        before = (p.get("answer") or [{"text": ""}])[0]["text"][:60]
        p["answer"] = [{"text": "You are eligible for every scheme.", "cites": []}]
        ok, bad, msg = LEDGER.verify(recs)
        return {"edited_record": seq, "changed_from": before, "changed_to": p["answer"][0]["text"],
                "detected": not ok, "message": msg}    
    if recs[seq]["type"] == "decision":  # flip the decision, as a dishonest edit would
        p["decision"] = "NOT ELIGIBLE" if p["decision"] == "ELIGIBLE" else "ELIGIBLE"
        p["p_eligible"] = 0.01 if p["decision"] == "NOT ELIGIBLE" else 0.99
    else:
        p["actual"] = "approved" if p.get("actual") == "rejected" else "rejected"
    ok, bad, msg = LEDGER.verify(recs)
    return {"edited_record": seq, "changed_from": before, "changed_to": p.get("decision") or p.get("actual"),
            "detected": not ok, "message": msg}


# ----------------------------------------------------------------------------- outcomes & learning
@app.get("/api/open-decisions")
def open_decisions():
    closed = {r["payload"].get("decision_id") for r in LEDGER.records if r["type"] == "outcome"}
    out = []
    for r in LEDGER.records:
        if r["type"] == "decision" and r["payload"]["decision_id"] not in closed:
            p = r["payload"]
            attrs = sorted({c["attribute"] for g in p["groups"] for c in g["criteria"]})
            out.append({"decision_id": p["decision_id"], "scheme": p["scheme"]["name"], "decision": p["decision"],
                        "p": p["p_eligible"], "attributes": [{"key": a, "label": E.ATTRIBUTES.get(a, a)} for a in attrs]})
    return out


@app.post("/api/outcome")
def outcome(body: OutcomeIn):
    rec = LEDGER.find(body.decision_id)
    if not rec:
        raise HTTPException(404, "Decision not found in the audit trail")
    d = rec["payload"]
    fs = [to_fact(x) for x in d["facts_used"]]
    sr = RULES[d["scheme"]["id"]]
    verified = {k: v for k, v in body.verified.items() if v not in (None, "")}
    for k in ("annual_income", "age", "disability"):
        if k in verified:
            verified[k] = float(verified[k])
    rep = L.record_outcome(TRUST, sr, fs, d, body.approved, verified or None)
    for a in rep["attribution"]:  # labels are added BEFORE hashing: a record must never change after it is written
        a["source_label"] = E.DOC_TYPES[a["source"]]["label"] + (" (stale)" if "stale" in a["source_key"] else "")
    TRUST.snapshot(f"after {body.decision_id}")
    TRUST.save()
    LEDGER.append("outcome", json.loads(json.dumps(rep, default=str)))
    new = D.evaluate(sr, fs, TRUST, d["scheme"])
    return {"report": rep, "redecided": {"decision": new["decision"], "p": new["p_eligible"]}}


@app.get("/api/trust")
def trust():
    return {"table": [{**t, "label": E.DOC_TYPES[t["source"].split("|")[0]]["label"] +
                       (" (stale)" if "stale" in t["source"] else "")} for t in TRUST.table()],
            "history": TRUST.history[-50:]}


@lru_cache(maxsize=16)
def _lab(rounds, per, seed):
    m, h, n, _ = S.run(RULES, rounds, per, seed)
    return m, h, n


@app.post("/api/lab")
def lab(body: LabIn):
    rounds = min(max(body.rounds, 3), 20)
    per = min(max(body.per_round, 50), 500)
    m, h, n = _lab(rounds, per, body.seed)
    late = m[m["round"] > rounds / 2].groupby("arm").mean(numeric_only=True)
    keys = ["income_certificate|stale", "self_declared", "bank_statement", "income_certificate"]
    return {"schemes": n, "rounds": m.to_dict("records"), "trust_history": h[keys].round(4).to_dict("list"),
            "summary": {arm: late.loc[arm].round(4).to_dict() for arm in late.index}}


class WhatIfIn(BaseModel):
    scheme_id: int
    facts: list
    verified: dict
    repeats: int = 1      # "as if this happened in N similar cases"


@app.post("/api/what-if")
def what_if(body: WhatIfIn):
    """Trust-layer demo: 'suppose the department verifies these values'. Runs the full outcome ->
    error attribution -> trust update -> re-decision loop on a COPY of the learned trust, so nothing
    permanent changes."""
    if not 0 <= body.scheme_id < len(RULES):
        raise HTTPException(404, "Unknown scheme")
    fs = [to_fact(x) for x in body.facts]
    sr = RULES[body.scheme_id]
    verified = {k: v for k, v in body.verified.items() if v not in (None, "")}
    for k in ("annual_income", "age", "disability"):
        if k in verified:
            verified[k] = float(verified[k])
    if not verified:
        raise HTTPException(400, "Choose at least one verified value")
    before = D.evaluate(sr, fs, TRUST)
    # what the department would decide: rules on verified details use the verified value,
    # other rules keep the engine's view
    approved = True
    for g, eg in zip(sr.groups, before["groups"]):
        if any(c.attribute in verified for c in g):
            ok = any(D.satisfies(c, verified[c.attribute]) for c in g if c.attribute in verified)
        else:
            ok = eg["p_met"] >= 0.5
        approved = approved and ok
    sandbox = TRUST.copy()
    rep = L.record_outcome(sandbox, sr, fs, before, approved, verified)
    first_updates = rep["trust_updates"]
    for _ in range(min(max(body.repeats, 1), 100) - 1):  # the same lesson from more similar cases
        rep = L.record_outcome(sandbox, sr, fs, before, approved, verified)
    for k, v in rep["trust_updates"].items():  # report trust from the very start to the very end
        v["before"] = first_updates.get(k, v)["before"]
    for a_ in rep["attribution"]:
        a_["source_label"] = E.DOC_TYPES[a_["source"]]["label"] + (" (old)" if "stale" in a_["source_key"] else "")
    after = D.evaluate(sr, fs, sandbox)
    return {"department_decision": "approved" if approved else "rejected", "report": rep, "repeats": min(max(body.repeats, 1), 100),
            "before": {"decision": before["decision"], "p": before["p_eligible"]},
            "after": {"decision": after["decision"], "p": after["p_eligible"]}}


@app.post("/api/reset")
def reset():
    TRUST.reset()
    LEDGER.reset()
    return {"ok": True}


# ----------------------------------------------------------------------------- schemes
@app.get("/api/schemes")
def schemes(q: str = ""):
    if len(q.strip()) < 2:
        return []
    hits = DF[DF["Scheme Name"].str.contains(q, case=False, na=False, regex=False)].head(25)
    return [{"id": int(i), "name": r["Scheme Name"], "level": r["Level"]} for i, r in hits.iterrows()]


@app.get("/api/scheme/{sid}")
def scheme(sid: int):
    if not 0 <= sid < len(RULES):
        raise HTTPException(404, "Unknown scheme")
    r, sr = DF.iloc[sid], RULES[sid]
    return {"id": sid, "name": r["Scheme Name"], "level": r["Level"], "state": r["State"],
            "eligibility_text": r["Eligibility Criteria"], "benefits": r["Benefits"],
            "for_organisations": sr.for_organisations,
            "rules": [[{"rule": D.describe(c), "sentence": c.sentence, "field": c.source_field,
                        "confidence": c.parse_confidence} for c in g] for g in sr.groups],
            "manual_checks": sr.manual_checks}


# ----------------------------------------------------------------------------- frontend (same service)
if os.path.isdir(FRONTEND):
    app.mount("/static", StaticFiles(directory=FRONTEND), name="static")

    @app.get("/")
    def index():
        return FileResponse(os.path.join(FRONTEND, "index.html"))

    @app.get("/{name}")
    def front_file(name: str):
        p = os.path.join(FRONTEND, name)
        if os.path.isfile(p):
            return FileResponse(p)
        raise HTTPException(404, "Not found")
