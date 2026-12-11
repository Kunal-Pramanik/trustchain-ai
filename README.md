<div align="center">

<img src="frontend/logo.svg" alt="TrustChain AI seal" width="130">

# TrustChain AI

### Government scheme eligibility you can verify

**Find every Indian government scheme a citizen qualifies for, and see exactly why: with the document line, the official rule, a confidence score, a tamper-evident record, and a system that learns from its own mistakes.**

[![Live Demo](https://img.shields.io/badge/Live%20Demo-trustchain--ai--frontend.vercel.app-233D8C?style=for-the-badge&logo=vercel&logoColor=white)](https://trustchain-ai-frontend.vercel.app)
[![API](https://img.shields.io/badge/API%20Docs-Render-1E7A4F?style=for-the-badge&logo=fastapi&logoColor=white)](https://trustchain-ai-12pg.onrender.com/docs)

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-TF--IDF-F7931E?logo=scikitlearn&logoColor=white)
![JavaScript](https://img.shields.io/badge/Frontend-HTML%20%7C%20CSS%20%7C%20JS-F7DF1E?logo=javascript&logoColor=black)
![Gemini](https://img.shields.io/badge/Google-Gemini-4285F4?logo=google&logoColor=white)
![Render](https://img.shields.io/badge/Backend-Render-46E3B7?logo=render&logoColor=black)
![Vercel](https://img.shields.io/badge/Frontend-Vercel-000000?logo=vercel&logoColor=white)

**SNH'26 · AI Track · Problem statement SNH-AI-05: TrustChain AI**

</div>

---

## Live links

| | Link |
|---|---|
| **Website** | **https://trustchain-ai-frontend.vercel.app** |
| Demo video | https://youtu.be/9hj47Ewdlpw |

> **Note:** the backend runs on Render's free tier, which sleeps when idle. The first visit can take up to a minute; the site shows a *"Starting the server"* message while it wakes up.

---

## Table of contents

1. [Overview](#overview)
2. [The problem](#the-problem)
3. [The solution](#the-solution)
4. [The trust layer: the heart of TrustChain](#the-trust-layer)
5. [Audited Case Agent](#case-agent)
6. [Key features](#key-features)
7. [System architecture](#system-architecture)
8. [How a decision is made](#how-a-decision-is-made)
9. [How TrustChain learns from its mistakes](#how-trustchain-learns)
10. [Measured results](#measured-results)
11. [Tech stack](#tech-stack)
12. [Project structure](#project-structure)
13. [API reference](#api-reference)
14. [Run it locally](#run-it-locally)
15. [Deployment](#deployment)
16. [Demo walkthrough](#demo-walkthrough)
17. [Accessibility and languages](#accessibility-and-languages)
18. [Data and disclosure](#data-and-disclosure)
19. [Limitations and roadmap](#limitations-and-roadmap)
20. [Author](#author)
---

<a id="overview"></a>
## Overview

**TrustChain AI** is a self-auditing decision engine for **4,644 central and state government schemes** across India.

A citizen enters their details and uploads documents. TrustChain checks them against every scheme open to them and decides **Eligible**, **Needs review** or **Not eligible**. What makes it different is what comes with every decision:

| Every decision comes with | Why it matters |
|---|---|
| **Receipts:** the exact line in the citizen's document *and* the exact sentence in the official scheme rules | Anyone can check the decision |
| **A confidence score** and the reasons behind it | It never pretends to be sure when it isn't |
| **Conflict and missing-information flags** | Disagreeing or old documents are surfaced, not hidden |
| **A tamper-evident audit record** (SHA-256 hash chain) | No one can quietly change a past decision |
| **Learning from real outcomes** | When it is wrong, it finds which document misled it and trusts that kind of document less |
| **An audited AI agent** that answers questions with citations | Every sentence is checked against tool results, and every step is recorded |

---

<a id="the-problem"></a>
## The problem

- India has **thousands of welfare schemes**, but citizens rarely know which ones they qualify for.
- When an application is rejected, nobody can see **why**: which rule failed, and which document was the reason.
- Documents often **disagree**. The income on a form, an old income certificate and a bank statement can all show different values.
- Most AI tools give an answer **without evidence**, **without confidence**, and **without accountability**. For decisions about people's welfare, that is not acceptable.

---

<a id="the-solution"></a>
## The solution

TrustChain treats every eligibility decision like an official file. It shows the evidence, states its confidence, records the decision permanently, and **improves when reality proves it wrong**.

```
Documents  ─►  facts with receipts  ─►  rules with receipts  ─►  weighted decision + confidence
     ▲                                                                       │
     │                                                                       ▼
 trust updated  ◄──  misleading document found  ◄──  real outcome  ◄──  locked in the audit chain
```

---

<a id="the-trust-layer"></a>
## The trust layer: the heart of TrustChain

Most AI systems give an answer and stop. TrustChain is built around **four promises**, and each one can be seen live in the app under **"Why you can trust this"**.

### 1. Every answer has receipts

- Every **fact** about the citizen keeps its provenance: document, line number, exact quote, issue date, how it was read (pattern reader or Gemini), and reading confidence.
- Every **rule** keeps the sentence from the official scheme text it was extracted from.
- Example: *Income ₹1,80,000*, from `income_certificate.txt`, line 7, issued 2021-06-14, marked **old**.

### 2. It says how sure it is, and why

- Each rule gets a probability **P(rule met)** from the trust-weighted votes of all the evidence. These combine into **P(eligible)**.
- It says **Eligible** only when the evidence is strong *and* agrees. Otherwise it says **Needs review** and gives the exact reason: documents disagree, a detail has no proof, a detail is only self-declared, or most official conditions need a human check.

### 3. Decisions cannot be quietly changed

- Every decision and outcome is appended to a ledger where each record contains the **SHA-256 hash of the previous record**.
- Changing any old record breaks the chain from that point. The app includes a **live tamper test** that edits a copy of the record and shows it being caught.

### 4. It finds its own mistakes and learns from them

- When the department's real decision arrives, TrustChain compares it with its prediction and runs **error attribution**: which document misled it?
- It then updates how much it trusts **each kind of document** (a Beta distribution per source type, with old documents tracked separately).
- **Example (Ravi, the demo farmer):** the department verifies his income as ₹3,10,450. After 50 similar cases, trust in the self-declared form falls from **0.60 to 0.17**, trust in the old certificate from **0.85 to 0.24**, and trust in the bank statement rises from **0.80 to 0.94**. His decision moves from *Needs review (52%)* to **Not eligible (30%)**, which is correct.
- **Nobody tells the system that old certificates are unreliable. It discovers this from outcomes.**

---
<a id="case-agent"></a>
## Audited Case Agent

A citizen can ask questions in plain English or Hindi (*"Which scheme should I apply for first?"*) from a pop-up on any page.
The answer comes from a **ReAct agent**: the LLM plans, calls a tool, reads the result and decides the next step, at most 6 times.

| Guarantee | How |
|---|---|
| **Read-only tools** | `get_profile`, `search_schemes`, `find_scheme`, `get_decision`, `missing_documents`. The agent can investigate, but only the decision engine decides |
| **Claim checker** | Every sentence must cite a tool result (T1, T2…). Numbers and verdicts are checked against the cited results. A failing answer is rewritten once; sentences that still fail are removed |
| **Audited** | Each step (tool, arguments, SHA-256 of the result) and the final answer go into the same hash chain as decisions. The tamper test catches edits |
| **Never breaks** | Models are picked automatically from each provider's model list, with fallback Gemini → Groq → a fixed plan with the same checks |

---
<a id="key-features"></a>
## Key features

### For citizens
| Feature | What it does |
|---|---|
| **Dashboard** | Schemes checked, eligible count, items needing review, applications, best matches, profile strength, recent audit activity |
| **My profile** | Details plus documents. Each detail is marked *proven by a document*, *documents disagree*, *document over 2 years old* or *only self-declared*, with what to upload to fix it |
| **Document checklist** | The documents that matter for *this* person, with how many of their schemes check each one |
| **Document reading** | Text and PDF documents are read locally. Photos and scans are read by Gemini, which must return the exact quote |
| **My schemes** | Every scheme open to the citizen (central + their state), with decision, confidence and flags |
| **Scheme decision analysis** | Final decision, confidence, verification status. Tabs: Summary, Eligibility check, Evidence (with an evidence map), Conflicts, Audit record, What-if. Side cards: scheme details, decision timeline, how the decision was made |
| **Plain-language explanations** | In English, Hindi, Gujarati, Bengali, Marathi, Tamil and Telugu |
| **My applications** | Status (recorded → approved or rejected), next steps, and what an official will check |
| **Saved profile** | Kept in the browser only (including an optional profile photo, shrunk to about 5–10 KB); no login needed |
| **Ask TrustChain** | Pop-up AI agent: answers with citation chips, a step-by-step trace, a claim check and an audit record |

### For officers
| Feature | What it does |
|---|---|
| **Audit trail** | The chained record of every decision and outcome, an integrity check, a tamper test, and a JSON download |
| **Close a case** | Enter the real outcome and verified values. See which evidence was misleading, and the trust updates |
| **Learning test** | Runs real schemes with simulated applicants to prove that learning reduces wrong approvals |
| **Scheme rules** | The official eligibility text next to the rules TrustChain extracted from it |

---

<a id="system-architecture"></a>
## System architecture

```mermaid
flowchart LR
    U["Citizen / Officer<br/>browser"] --> FE["Frontend<br/>HTML · CSS · JavaScript<br/>(Vercel)"]
    FE -- "REST / JSON" --> API["FastAPI backend<br/>(Render)"]

    subgraph Backend["Backend engine (Python)"]
        API --> EV["evidence.py<br/>facts with provenance"]
        API --> RU["rules.py<br/>official text → checkable rules"]
        EV --> DE["decision.py<br/>trust-weighted evidence,<br/>conflicts, confidence"]
        RU --> DE
        API --> AG["agent.py<br/>Case Agent: ReAct loop,<br/>read-only tools, claim checker"]
        AG --> DE
        AG --> LG    
        TR["trust.py<br/>learned trust per document type"] --> DE
        DE --> LG["ledger.py<br/>SHA-256 hash-chained audit trail"]
        LG --> LE["learning.py<br/>outcomes, error attribution"]
        LE --> TR
        SIM["simulate.py<br/>learning test"] --> LE
    end

    DATA[("myscheme.csv<br/>4,644 schemes")] --> RU
    API -. "optional" .-> LLM["Gemini / Groq (auto-selected models)<br/>read photos, explain, run the agent"]
```

### Request flow: from documents to a recorded decision

```mermaid
sequenceDiagram
    participant C as Citizen
    participant F as Frontend
    participant B as Backend
    participant L as Audit ledger
    C->>F: Enter details, upload documents
    F->>B: POST /api/facts
    B-->>F: Facts with provenance, profile status, conflicts
    F->>B: POST /api/screen
    B-->>F: Decision for every scheme open to the citizen
    C->>F: Open a scheme
    F->>B: POST /api/decision
    B-->>F: Rules, votes, confidence, evidence map, reasons
    C->>F: Apply
    F->>B: POST /api/issue
    B->>B: Recompute the decision on the server
    B->>L: Append record (hash of previous record included)
    B-->>F: Entry number + hash
```

---

<a id="how-a-decision-is-made"></a>
## How a decision is made

```mermaid
flowchart TD
    A["Official eligibility text<br/>e.g. 'annual income should not exceed ₹3,00,000'"] --> B["Rule: annual_income ≤ 300000<br/>(source sentence kept)"]
    C["Facts about the citizen<br/>form ₹1.5 L · old certificate ₹1.8 L · bank ₹3.1 L"] --> D
    B --> D["Each fact votes met / not met<br/>weight = learned trust × reading confidence"]
    D --> E["P(rule met) = weighted share of 'met' votes,<br/>pulled toward 50% when evidence is thin"]
    E --> F["P(eligible) = product of rules<br/>(OR-groups take the best option)"]
    F --> G{"Label"}
    G -- "≥ 70%, no conflict,<br/>nothing missing" --> H["ELIGIBLE"]
    G -- "≤ 30%" --> I["NOT ELIGIBLE"]
    G -- "everything else" --> J["NEEDS REVIEW<br/>with the exact reasons"]
```

**Rule extraction:** each scheme's free-text eligibility is turned into checks on age, income (monthly amounts converted to annual), gender, social category, state, BPL, disability %, occupation and widowhood. Negations ("must not be less than 18"), soft wording ("priority will be given to…") and "or" conditions are handled. Conditions that cannot be checked automatically are **listed for a human, never silently dropped**.

**Why no black-box model in the decision?** For decisions about people's welfare, every step must be explainable and auditable. TrustChain uses transparent maths (weighted votes, Beta distributions, hash chains, counterfactual re-runs) so that it can always say *why*, and *which document* misled it.

---

<a id="how-trustchain-learns"></a>
## How TrustChain learns

```mermaid
flowchart LR
    A["Decision recorded"] --> B["Department decides:<br/>approved / rejected<br/>(+ verified values)"]
    B --> C{"Verified values<br/>available?"}
    C -- "Yes" --> D["Check every fact<br/>against the truth"]
    C -- "No" --> E["Counterfactual: re-run the decision<br/>without each fact"]
    D --> F["Misleading sources: β + 1<br/>Correct sources: α + 1"]
    E --> F
    F --> G["Trust = α / (α + β)<br/>per document type<br/>(old documents tracked separately)"]
    G --> H["Next decisions use the new trust"]
```

- **Brier score** tracks how well-calibrated predictions are.
- Every outcome is also written to the audit chain, so learning itself is auditable.

---

<a id="measured-results"></a>
## Measured results

### Reading the official rules (all 4,644 schemes)
| Metric | Result |
|---|---|
| Schemes with checkable rules extracted from their text | **3,564 (77%)** |
| Checkable rules, each linked to its source sentence | **10,648** |
| Organisation-only schemes detected and excluded for citizens | **281** |
| Precision on a larger hand-labelled sample (78 regex rules, see below) | **70.5%** |
| Time to screen one citizen against ~1,100 schemes | **~0.2 seconds** |

### LLM rule extraction vs regex (80 sampled schemes, 138 hand-labelled rules)

`backend/llm_rules.py` asks Gemini to extract eligibility rules. A guard rejects any rule whose quote is not in the
official text, or whose number is not in its quote. Results: `backend/eval/results.json`.

| Method | Precision | Pooled recall |
|---|---|---|
| Regex parser | 70.5% | 57.3% |
| LLM + quote guard | 78.0% | 81.2% |
| **Regex and LLM agree** | **92.5%** | 38.5% |

- The guard blocked 5 of 104 LLM rules (4.8%), including 2 quotes not present in the official text.
- Schemes with a checkable rule (excluding State, already known from the data): **40 → 47 of 80**, with 19 new rules.
- Limits: single annotator (the author); recall is pooled over the correct rules found by either method. Not yet used in live decisions.

### Learning from outcomes (5 random seeds × 10 rounds × 200 applications)

The test uses 163 real income-based schemes and synthetic applicants whose true income is known:
- 45% under-report their income on the form
- 40% of income certificates are 3 years old
- bank statements are close to the truth

Figures are averaged over the second half of each run.

| Metric | Without learning | **With learning** |
|---|---|---|
| Wrong approvals | 5.9% | **3.0%** (halved) |
| Accuracy | 93.3% | **95.7%** |
| Accuracy for applicants who under-report income | 90.7% | **93.2%** |
| Brier score (lower is better) | 0.079 | **0.073** |
| Trust in income certificates over 2 years old | 0.85 | **≈ 0.02**, learned purely from outcomes |

---

<a id="tech-stack"></a>
## Tech stack

| Layer | Technology | Used for |
|---|---|---|
| Backend | **Python 3.11, FastAPI, Uvicorn** | REST API, also serves the website |
| Data | **pandas, NumPy** | Loading and processing 4,644 schemes |
| Ranking | **scikit-learn (TF-IDF)** | Ordering schemes by "what help are you looking for"; never used to decide eligibility |
| Documents | **pypdf** + pattern readers | Local reading of text and PDF documents |
| AI layer (optional) | **Google Gemini API, Groq API** (free tiers, models auto-selected from each provider's model list) | Reading photos and scans; plain-language explanations; the audited Case Agent; offline rule-extraction evaluation. Fallback Gemini → Groq → template |
| Integrity | **SHA-256 hash chain** | Tamper-evident audit trail |
| Learning | **Beta-distribution trust**, counterfactual attribution | Learning which document types to trust |
| Frontend | **HTML, CSS, vanilla JavaScript** (no build step) | Dashboard UI, English/Hindi, accessibility |
| Fonts | **Martel, Mukta** (Google Fonts) | Latin + Devanagari support |
| Hosting | **Render** (backend), **Vercel** (frontend), **GitHub** | Deployment and source code |

---

<a id="project-structure"></a>
## Project structure

```
trustchain-ai/
├── backend/
│   ├── main.py            # FastAPI app: all API endpoints, also serves the frontend
│   ├── rules.py           # official eligibility text → checkable rules (with source sentence)
│   ├── evidence.py        # facts with provenance: document, line, quote, date, method
│   ├── decision.py        # trust-weighted evidence → P(rule met) → decision, conflicts, reasons
│   ├── trust.py           # Beta-distribution trust per document type
│   ├── ledger.py          # SHA-256 hash-chained audit trail + integrity check
│   ├── learning.py        # outcomes, error attribution, trust updates
│   ├── simulate.py        # learning test on real schemes with synthetic applicants
│   ├── llm.py             # optional Gemini / Groq layer with fallbacks
│   ├── agent.py           # audited Case Agent: ReAct loop, read-only tools, claim checker
│   ├── llm_rules.py       # LLM rule extraction + quote guard + evaluation
│   ├── eval/              # extraction output, hand-labelled sheet, results.json
│   ├── data/
│   │   └── myscheme.csv   # 4,644 schemes (myScheme portal)
│   ├── samples/           # three fictional demo citizens and their documents
│   │   ├── personas.json
│   │   ├── ravi/  sunita/  arjun/
│   └── state/             # audit trail + learned trust at runtime (git-ignored)
├── frontend/
│   ├── index.html         # app shell: sidebar, pages, icons
│   ├── styles.css         # design system and responsive layout
│   ├── app.js             # all page logic
│   ├── i18n.js            # Hindi interface text
│   ├── config.js          # where the backend lives (Render URL)
│   ├── logo.svg  favicon.svg
│   └── vercel.json
├── render.yaml            # Render Blueprint for the backend
├── requirements.txt
├── .env.example           # GEMINI_API_KEY / GROQ_API_KEY (optional)
└── README.md
```

---

<a id="api-reference"></a>
## API reference

Interactive docs: **https://trustchain-ai-12pg.onrender.com/docs**

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Service status |
| GET | `/api/meta` | Scheme counts, states, occupations, document types, AI status |
| GET | `/api/personas` | Demo citizens and their documents |
| POST | `/api/facts` | Form + documents → facts with provenance, profile status, conflicts |
| POST | `/api/upload` | Read an uploaded document (text, PDF, or photo via Gemini) |
| POST | `/api/checklist` | Documents that matter for this citizen |
| POST | `/api/screen` | Decide every scheme open to the citizen |
| POST | `/api/decision` | Full decision record for one scheme |
| POST | `/api/explain` | Plain-language explanation in a chosen language |
| POST | `/api/agent` | Case Agent: question → cited answer, claim check, step trace; recorded in the audit trail |
| GET | `/api/models` | Which Gemini / Groq models were auto-selected |
| POST | `/api/issue` | Recompute the decision on the server and write it to the audit trail |
| POST | `/api/applications` | Status of a citizen's applications |
| GET | `/api/ledger` · `/api/ledger-export` · `/api/ledger/{seq}` | Read the audit trail |
| GET | `/api/verify` | Verify the whole hash chain |
| POST | `/api/tamper-test` | Edit a *copy* of the ledger and show that verification catches it |
| GET | `/api/open-decisions` | Decisions waiting for an outcome |
| POST | `/api/outcome` | Record a real outcome → error attribution → trust update |
| POST | `/api/what-if` | Simulate an outcome on a *copy* of trust (nothing permanent changes) |
| GET | `/api/trust` | Current learned trust per document type |
| POST | `/api/lab` | Run the learning test |
| GET | `/api/schemes` · `/api/scheme/{id}` | Search schemes; official text next to the extracted rules |

---

<a id="run-it-locally"></a>
## Run it locally

**Requirements:** Python 3.10 or newer.

```bash
git clone https://github.com/Kunal-Pramanik/trustchain-ai.git
cd trustchain-ai

python -m venv venv
# Windows:        venv\Scripts\activate
# macOS / Linux:  source venv/bin/activate

pip install -r requirements.txt
uvicorn backend.main:app --reload
```

Open **http://localhost:8000**. The backend serves the website too.

**Optional AI layer:** copy `.env.example` to `.env`, add `GEMINI_API_KEY` and/or `GROQ_API_KEY`, and restart. Without keys, everything works except reading photos; explanations then use a template.

**Reproduce the rule-extraction evaluation:** `python backend/llm_rules.py score` (uses the saved results; `extract` calls the LLM again).
---

<a id="deployment"></a>
## Deployment

| Part | Platform | How |
|---|---|---|
| Backend | **Render** (free) | New → **Blueprint** → select the repo. `render.yaml` defines the build and start commands. Add `GEMINI_API_KEY` / `GROQ_API_KEY` as environment variables |
| Frontend | **Vercel** (free) | Import the repo, set **Root Directory = `frontend`**, Framework = **Other**, then deploy. `frontend/config.js` points to the Render URL |
| Optional | Render env var `ALLOWED_ORIGINS` | Restrict the API to the Vercel domain |

Every `git push` to `main` redeploys both automatically.

---

<a id="demo-walkthrough"></a>
## Demo walkthrough

1. Open the website and choose **See a demo → Ravi Patel** (a farmer in Gujarat with conflicting income documents).
2. **My profile:** the income shows *Documents disagree*: the form says ₹1.5 L, a 2021 certificate (marked *old*) says ₹1.8 L, and the bank statement says ₹3.1 L. Each value shows its exact line.
3. **My schemes:** 1,119 schemes are checked in under a second. Filter *Needs review → Only where documents disagree*.
4. On **My schemes**, a bubble asks *"Questions about these results?"*. Ask **"Which scheme should I apply for first?"** and click a citation chip to see the exact tool result. Open **Audit trail**: the agent's run is recorded there too.
5. Open a scheme. You see the **decision analysis page**: final decision, confidence, verification status, eligibility breakdown, key evidence, the evidence map and the decision timeline.
6. Click **Apply and record the decision**. The decision is written to the audit chain.
7. **Why you can trust this:**
   - receipts and confidence
   - the live chain check and **tamper test**
   - the **what-if**: the department verifies ₹3,10,450 across 50 similar cases, so trust shifts and the decision corrects itself
8. **For officers:** check the **Audit trail**, **Close a case** with a real outcome, and run the **Learning test**.
9. Switch to **हिंदी** at any time.

---

<a id="accessibility-and-languages"></a>
## Accessibility and languages

- Full **Hindi / English** interface, plus explanations in **7 Indian languages**
- A **bigger-text** mode, keyboard navigation with visible focus, a skip link, and labelled controls for screen readers
- Responsive layout: on phones the sidebar becomes a slide-out menu
- Respects **reduced motion**
- Profile data and the profile photo stay in the **visitor's browser**; the name is never sent to the server

---

<a id="data-and-disclosure"></a>
## Data and disclosure

- **Scheme data:** 4,644 schemes from the public **myScheme portal** (myscheme.gov.in), scraped and cleaned by the author for his earlier project *SarkariYojana AI* (a RAG chatbot). Only the dataset is reused. The rule parser, evidence and provenance model, decision engine, audit ledger, learning loop, API and interface are **new work for SNH'26**.
- **Demo citizens and their documents are fictional.** Learning-test applicants are synthetic; the schemes and their rules are real.
- **Third-party services:** Google Gemini API and Groq API (optional, free tiers); Google Fonts (Martel, Mukta; SIL Open Font License).
- **Open-source libraries:** FastAPI, Uvicorn, pandas, NumPy, scikit-learn, pypdf, requests, python-dotenv.
- AI-assisted development was used.
- TrustChain AI is an independent student project. It is **not** an official government service.

---

<a id="limitations-and-roadmap"></a>
## Limitations and roadmap

| Current limitation | Planned improvement |
|---|---|
| The rule parser is pattern-based (70.5% precise on 78 hand-labelled rules) | Use regex–LLM agreement (92.5% precise) as a confidence signal in live decisions |
| Rules are combined as if independent | Model dependencies between related conditions |
| Learning is demonstrated in simulation, because real approval records are not public | Pilot with real outcomes from a department or a Common Service Centre |
| Free-tier storage resets on restart | A persistent database for the ledger and trust (e.g. PostgreSQL) |
| Bank-statement credits are used as a proxy for income | Read itemised transactions |
| Profiles are saved per browser | Optional login with DigiLocker-style document consent |
| The agent uses shared free-tier API quota (30 questions/hour limit) | Paid or self-hosted model for production |
---

<a id="author"></a>
## Author

<table>
  <tr>
    <td align="center">
      <br>
      <b>Kunal Pramanik</b><br>
      M.Sc. Data Science<br>
      <a href="pramanikkunal65@gmail.com">Email: @Kunal-Pramanik</a>
    </td>
  </tr>
</table>

