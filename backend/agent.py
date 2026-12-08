"""
Case Agent: an LLM that answers a citizen's question by calling TrustChain's own tools, one step at
a time (a ReAct loop: think -> call a tool -> read the result -> decide the next step -> answer).

What makes it trustworthy, and different from an ordinary chatbot:
  1. READ-ONLY TOOLS. The agent can look things up but can never issue, approve or change a decision.
     Only the decision engine decides; the agent investigates and explains.
  2. CLAIM CHECKER. Every sentence of the answer must cite the tool results (T1, T2, ...) it relies on.
     Numbers and verdicts in a sentence are checked against those results. A sentence that fails is
     sent back to the LLM once for repair; if it still fails, it is removed (a blocked hallucination).
  3. AUDITED. Every step (tool, arguments, SHA-256 of the result) and the final answer are written to
     the same hash-chained ledger as the decisions, so an officer can replay what the agent did.
  4. BOUNDED. At most MAX_STEPS tool calls. With no LLM available it follows a fixed plan instead, so
     the feature never breaks.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from collections import deque

import requests

import decision as D
import evidence as E
import llm

MAX_STEPS = 6
MAX_RESULT_CHARS = 1800
RATE_LIMIT = (30, 3600)          # at most 30 agent questions per hour (shared free API quota)
_recent: deque = deque()

DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
NUM_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")


# ============================================================================ tools (read-only)
def _pct(p):
    return f"{round(p * 100)}%"


def _screen(ctx, query):
    key = query.strip().lower()
    if key not in ctx["_screen_cache"]:
        ctx["_screen_cache"][key] = D.screen_all(ctx["rules"], ctx["df"], ctx["facts"], ctx["trust"],
                                                 query, ctx["vec"], ctx["mat"], case_id=ctx.get("case_id"))
    return ctx["_screen_cache"][key]


def _evaluate(ctx, sid):
    sid = int(sid)
    if not 0 <= sid < len(ctx["rules"]):
        raise ValueError(f"no scheme with id {sid}")
    if sid not in ctx["_decision_cache"]:
        row = ctx["df"].iloc[sid]
        meta = {"level": row["Level"], "benefits": str(row["Benefits"])[:300]}
        ctx["_decision_cache"][sid] = D.evaluate(ctx["rules"][sid], ctx["facts"], ctx["trust"], meta)
    return ctx["_decision_cache"][sid]


def tool_get_profile(ctx, args):
    rows = [{"detail": r["label"], "value": r["value"], "status": r["status"], "provide": r["provide"]}
            for r in ctx["profile"] if r["status"] != "missing" or r["provide"]]
    return {"profile": rows, "conflicts": [c["summary"] for c in ctx["conflicts"]],
            "state": D.candidate_state(ctx["facts"], ctx["trust"])}


def tool_search_schemes(ctx, args):
    query = str(args.get("query") or ctx.get("need") or "")
    want = str(args.get("decision") or "any").upper()
    limit = min(max(int(args.get("limit") or 5), 1), 8)
    res = _screen(ctx, query)
    if want in ("ELIGIBLE", "NEEDS REVIEW", "NOT ELIGIBLE"):
        res = [d for d in res if d["decision"] == want]
    counts = {}
    for d in _screen(ctx, query):
        counts[d["decision"]] = counts.get(d["decision"], 0) + 1
    if query.strip():  # rank by how well it matches what they asked for; schemes they cannot get go last
        res = sorted(res, key=lambda d: (d["decision"] == "NOT ELIGIBLE", -d["relevance"]))
    return {"query": query, "counts_all_schemes": counts,
            "schemes": [{"scheme_id": d["scheme"]["id"], "name": d["scheme"]["name"], "level": d["scheme"]["level"],
                         "decision": d["decision"], "p_eligible": _pct(d["p_eligible"]),
                         "sources_disagree": bool(d["conflicts"]),
                         "missing": [E.ATTRIBUTES[a] for a in d["missing_information"]]} for d in res[:limit]]}


def tool_find_scheme(ctx, args):
    name = str(args.get("name") or "").strip()
    if len(name) < 3:
        raise ValueError("give at least 3 letters of the scheme name")
    df = ctx["df"]
    hits = df[df["Scheme Name"].str.contains(name, case=False, na=False, regex=False)].head(5)
    if hits.empty:  # fall back to text similarity
        sims = (ctx["mat"] @ ctx["vec"].transform([name]).T).toarray().ravel()
        hits = df.iloc[sims.argsort()[::-1][:5]]
    return {"matches": [{"scheme_id": int(i), "name": r["Scheme Name"], "level": r["Level"],
                         "state": r["State"] if isinstance(r["State"], str) else ""} for i, r in hits.iterrows()]}


def tool_get_decision(ctx, args):
    d = _evaluate(ctx, args.get("scheme_id"))
    return {"scheme_id": d["scheme"]["id"], "name": d["scheme"]["name"], "decision": d["decision"],
            "p_eligible": _pct(d["p_eligible"]),
            "rules": [{"rule": c["rule"], "status": c["status"],
                       "official_text": (c["rule_source"]["sentence"] or "")[:160]}
                      for g in d["groups"] for c in g["criteria"]],
            "conflicts": [c["summary"] for c in d["conflicts"]],
            "reasons": d["reasons"], "manual_checks": len(d["manual_checks"]),
            "benefits": d["scheme"].get("benefits", "")}


def tool_missing_documents(ctx, args):
    d = _evaluate(ctx, args.get("scheme_id"))
    out = []
    conflict_attrs = {c["attribute"] for c in d["conflicts"]}
    for a in d["missing_information"]:
        out.append({"detail": E.ATTRIBUTES[a], "problem": "no evidence at all",
                    "provide": [E.DOC_TYPES[x]["label"] for x in E.DOCS_FOR[a]]})
    for a in d["unverified_attributes"]:
        out.append({"detail": E.ATTRIBUTES[a], "problem": "only self-declared",
                    "provide": [E.DOC_TYPES[x]["label"] for x in E.DOCS_FOR[a]]})
    for a in sorted(conflict_attrs):
        out.append({"detail": E.ATTRIBUTES[a], "problem": "documents disagree",
                    "provide": ["a recent " + E.DOC_TYPES[x]["label"].lower() for x in E.DOCS_FOR[a]]})
    return {"scheme_id": d["scheme"]["id"], "name": d["scheme"]["name"], "decision": d["decision"],
            "to_fix": out, "nothing_missing": not out}


TOOLS = {
    "get_profile": (tool_get_profile, "{}", "what TrustChain knows about the citizen, how well each detail is proven, and conflicts"),
    "search_schemes": (tool_search_schemes, '{"query": "what help they need, e.g. pension", "decision": "ELIGIBLE|NEEDS REVIEW|NOT ELIGIBLE|any", "limit": 5}',
                       "screens all 4,644 schemes for this citizen; returns the best matches with verdicts"),
    "find_scheme": (tool_find_scheme, '{"name": "part of a scheme name"}', "finds a scheme id by name"),
    "get_decision": (tool_get_decision, '{"scheme_id": 123}', "the engine's verdict for one scheme, rule by rule, with the official text"),
    "missing_documents": (tool_missing_documents, '{"scheme_id": 123}', "what is missing, only self-declared, or in conflict for one scheme, and which documents fix it"),
}


def run_tool(ctx, name, args):
    fn = TOOLS[name][0]
    return fn(ctx, args if isinstance(args, dict) else {})


def _summary(name, res):
    if "error" in res:
        return "error: " + res["error"]
    if name == "get_profile":
        return f"{len(res['profile'])} details, {len(res['conflicts'])} conflict(s)"
    if name == "search_schemes":
        return f"{len(res['schemes'])} scheme(s) for '{res['query'] or 'any need'}'"
    if name == "find_scheme":
        return f"{len(res['matches'])} match(es)"
    if name == "get_decision":
        return f"{res['name']}: {res['decision']} ({res['p_eligible']})"
    if name == "missing_documents":
        return f"{res['name']}: {len(res['to_fix'])} thing(s) to fix"
    return ""


# ============================================================================ claim checker
def _walk(x):
    if isinstance(x, dict):
        for v in x.values():
            yield from _walk(v)
    elif isinstance(x, list):
        yield len(x)
        for v in x:
            yield from _walk(v)
    else:
        yield x


def _allowed_numbers(results: list, question: str) -> set:
    nums = set()
    for res in results + [question]:
        for v in _walk(res):
            if isinstance(v, bool):
                continue
            if isinstance(v, (int, float)):
                vals = [float(v)]
            else:
                vals = [float(m.replace(",", "")) for m in NUM_RE.findall(str(v).translate(DEV_DIGITS))]
            for n in vals:
                nums.add(n)
                if 0 < n <= 1:
                    nums.add(round(n * 100))
                if n >= 1000:          # ₹1,50,000 may be written as 1.5 lakh or 150 thousand
                    nums.add(round(n / 100000, 2))
                    nums.add(round(n / 1000, 1))
    return nums


def _verdicts(results: list) -> set:
    out = set()
    for res in results:
        for k, v in _iter_items(res):
            if k == "decision":
                out.add(v)
    return out


def _iter_items(x):
    if isinstance(x, dict):
        for k, v in x.items():
            yield k, v
            yield from _iter_items(v)
    elif isinstance(x, list):
        for v in x:
            yield from _iter_items(v)


VERDICT_PATTERNS = [
    ("NOT ELIGIBLE", re.compile(r"not eligible|ineligible|पात्र नहीं", re.I)),
    ("NEEDS REVIEW", re.compile(r"needs? review|under review|समीक्षा", re.I)),
    ("ELIGIBLE", re.compile(r"\b(?:you are|you're|is|are) eligible\b|पात्र हैं|पात्र है", re.I)),
]


def check_answer(answer: list, results: dict, question: str) -> list:
    """Returns one report per sentence: {text, cites, ok, problems}."""
    report = []
    for s in answer:
        text = str(s.get("text", "")).strip()
        cites = [c for c in s.get("cites", []) if isinstance(c, str)]
        problems = []
        valid = [c for c in cites if c in results]
        if not valid:
            problems.append("cites no tool result")
        cited = [results[c] for c in valid]
        allowed = _allowed_numbers(cited, question)
        for m in NUM_RE.findall(text.translate(DEV_DIGITS)):
            n = float(m.replace(",", ""))
            if not any(abs(n - a) <= max(0.51, 0.005 * abs(a)) for a in allowed):
                problems.append(f"number {m} is not in the cited results")
        verdicts = _verdicts(cited)
        low = text
        for verdict, pat in VERDICT_PATTERNS:
            if pat.search(low):
                if verdict not in verdicts:
                    problems.append(f"says '{verdict.lower()}' but the cited results do not")
                low = pat.sub(" ", low)  # 'not eligible' must not also count as 'eligible'
        report.append({"text": text, "cites": valid, "ok": not problems, "problems": problems})
    return report


# ============================================================================ the LLM
PROMPT = """You are TrustChain's case agent for Indian government welfare schemes. A citizen asked a question.
Investigate it by calling tools, then answer. You can NOT issue, approve or change any decision: you only
report what the tools return.

TOOLS (name, arguments, what it returns):
{tools}

Reply with exactly ONE JSON object each turn. Either call a tool:
{{"thought": "short reason", "tool": "<name>", "args": {{...}}}}
or, when you have enough information, give the final answer:
{{"thought": "short reason", "answer": [{{"text": "one short sentence", "cites": ["T1"]}}]}}

Rules for the final answer:
- Write it in {language}, 3 to 8 short sentences, plain words a citizen understands.
- Every sentence must cite the ids (T1, T2, ...) of the tool results that support it.
- Copy numbers, percentages, scheme names and verdicts exactly from the cited results. Never invent a
  scheme, amount, document or rule. Do not mention scheme ids.
- Say what the citizen should do next. If the tools cannot answer the question, say so honestly.

CITIZEN'S QUESTION: {question}

STEPS SO FAR:
{steps}

{budget}"""


def _tools_text():
    return "\n".join(f"- {n} {a}: {d}" for n, (_, a, d) in TOOLS.items())


def _call_llm(prompt: str, usage: dict):
    """JSON from Gemini, or Groq if Gemini fails. Raises llm.LLMError if both fail."""
    last = None
    for name, fn in (("Gemini", lambda: llm._gemini([{"text": prompt}])),
                     ("Groq", lambda: llm._groq(prompt, json_mode=True))):
        if not llm.keys()[name.lower()]:
            continue
        try:
            out = llm._json(fn())
            usage["calls"] += 1
            usage["prompt_tokens_est"] += len(prompt) // 4
            usage["providers"].append(name)
            if not isinstance(out, dict):
                raise ValueError("not a JSON object")
            return out
        except (llm.LLMError, ValueError, requests.RequestException) as e:
            last = e
    raise llm.LLMError(str(last) if last else "no LLM key set")


# ============================================================================ the loop
def _steps_text(steps):
    if not steps:
        return "(none yet)"
    out = []
    for s in steps:
        out.append(f"{s['id']} {s['tool']} {json.dumps(s['args'], ensure_ascii=False)} ->\n"
                   f"{json.dumps(s['result'], ensure_ascii=False, default=str)[:MAX_RESULT_CHARS]}")
    return "\n\n".join(out)


def _add_step(ctx, steps, results, tool, args, thought=""):
    sid = f"T{len(steps) + 1}"
    try:
        res = run_tool(ctx, tool, args)
    except Exception as e:  # a bad argument is shown to the agent so it can correct itself
        res = {"error": str(e)[:200]}
    results[sid] = res
    steps.append({"id": sid, "tool": tool, "args": args, "thought": str(thought)[:300], "result": res,
                  "summary": _summary(tool, res),
                  "result_sha256": hashlib.sha256(json.dumps(res, sort_keys=True, ensure_ascii=False,
                                                             default=str).encode()).hexdigest()})


def _fallback(ctx, question, steps, results):
    """No LLM available: follow a fixed, sensible plan and write the answer from a template."""
    _add_step(ctx, steps, results, "get_profile", {})
    _add_step(ctx, steps, results, "search_schemes", {"query": ctx.get("need") or question, "limit": 5})
    found = results[steps[-1]["id"]].get("schemes", [])
    answer = []
    s_id = steps[-1]["id"]
    for c in results["T1"].get("conflicts", [])[:2]:
        answer.append({"text": f"Your documents disagree. {c}. A recent official document will settle it.", "cites": ["T1"]})
    if not found:
        return [{"text": "I could not find a matching scheme for this profile.", "cites": [s_id]}]
    top = next((x for x in found if x["decision"] != "NOT ELIGIBLE"), found[0])
    answer.append({"text": f"The best match for your question is {top['name']}, marked {top['decision'].lower()} "
                           f"with an estimated chance of {top['p_eligible']}.", "cites": [s_id]})
    _add_step(ctx, steps, results, "missing_documents", {"scheme_id": top["scheme_id"]})
    m = results[steps[-1]["id"]]
    for x in m.get("to_fix", [])[:3]:
        answer.append({"text": f"For {x['detail'].lower()} ({x['problem']}), please provide: {', '.join(x['provide'])}.",
                       "cites": [steps[-1]["id"]]})
    if not m.get("to_fix"):
        answer.append({"text": "Nothing is missing for this scheme; you can apply from My schemes."
                       if top["decision"] == "ELIGIBLE" else
                       "Nothing is missing from your documents; some conditions of this scheme must be checked by an officer."
                       if top["decision"] == "NEEDS REVIEW" else
                       "Your documents are complete, but the rules of this scheme do not fit your profile.",
                       "cites": [steps[-1]["id"]]})
    found = [x for x in found if x is not top]
    if found:
        answer.append({"text": "Other matches: " + "; ".join(f"{x['name']} ({x['decision'].lower()})" for x in found[:3]) + ".",
                       "cites": [s_id]})
    return answer


def rate_limited() -> bool:
    now = time.time()
    while _recent and now - _recent[0] > RATE_LIMIT[1]:
        _recent.popleft()
    if len(_recent) >= RATE_LIMIT[0]:
        return True
    _recent.append(now)
    return False


def run(ctx: dict, question: str, language: str = "English") -> dict:
    ctx.setdefault("_screen_cache", {})
    ctx.setdefault("_decision_cache", {})
    steps, results = [], {}
    usage = {"calls": 0, "prompt_tokens_est": 0, "providers": []}
    answer, mode, repaired, note = None, "agent", False, ""
    t0 = time.time()

    def prompt(extra=""):
        left = MAX_STEPS - len(steps)
        budget = (f"You have {left} tool call(s) left." if left > 0 else
                  "You have no tool calls left: give the final answer now.") + extra
        return PROMPT.format(tools=_tools_text(), language=language, question=question,
                             steps=_steps_text(steps), budget=budget)

    try:
        while answer is None:
            out = _call_llm(prompt(), usage)
            if "answer" in out and isinstance(out["answer"], list):
                answer = out["answer"]
            elif out.get("tool") in TOOLS and len(steps) < MAX_STEPS:
                _add_step(ctx, steps, results, out["tool"], out.get("args") or {}, out.get("thought", ""))
            elif len(steps) >= MAX_STEPS:
                out = _call_llm(prompt(), usage)  # one last chance to answer
                answer = out.get("answer") if isinstance(out.get("answer"), list) else []
            else:
                raise ValueError(f"unknown tool {out.get('tool')!r}")
        report = check_answer(answer, results, question)
        bad = [r for r in report if not r["ok"]]
        if bad:  # one repair round: show the agent exactly which claims failed and why
            repaired = True
            fix = "\n\nYOUR PREVIOUS ANSWER FAILED THE CLAIM CHECK. Rewrite the whole answer. Failed sentences:\n" + \
                  "\n".join(f"- \"{r['text']}\": {'; '.join(r['problems'])}" for r in bad) + \
                  "\nGive the final answer now, as JSON with an \"answer\" list."
            out = _call_llm(prompt(fix), usage)
            if isinstance(out.get("answer"), list):
                report = check_answer(out["answer"], results, question)
    except (llm.LLMError, ValueError, TypeError) as e:
        mode, note = "fixed plan (LLM unavailable)", str(e)[:200]
        if not steps or answer is None:
            steps, results = [], {}
            report = check_answer(_fallback(ctx, question, steps, results), results, question)

    kept = [r for r in report if r["ok"]]
    removed = [r for r in report if not r["ok"]]
    if not kept:
        _add_step(ctx, steps, results, "search_schemes", {"query": ctx.get("need") or question, "limit": 3})
        kept = [{"text": "I could not give a fully verified answer. Here are the closest schemes the engine found; "
                         "open them in My schemes for details.", "cites": [steps[-1]["id"]], "ok": True, "problems": []}]
        mode += " · safe fallback"
    return {
        "question": question, "language": language, "mode": mode, "note": note,
        "answer": [{"text": r["text"], "cites": r["cites"]} for r in kept],
        "removed": [{"text": r["text"], "problems": r["problems"]} for r in removed],
        "check": {"claims": len(report), "verified": len(kept), "removed": len(removed), "repaired": repaired},
        "steps": [{k: s[k] for k in ("id", "tool", "args", "thought", "summary", "result_sha256")} for s in steps],
        "results": {k: v for k, v in results.items()},
        "usage": {**usage, "seconds": round(time.time() - t0, 2)},
    }
