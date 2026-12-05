# TrustChain AI

**Find the government schemes you qualify for, and see exactly why.**
Built by **Kunal Pramanik** for SNH'26 (AI track, SNH-AI-05: TrustChain AI).

TrustChain checks a citizen against **4,644 central and state schemes** across India. For every decision it shows:
- the line in the citizen's document the decision relies on (provenance)
- the line in the official scheme rules it is checking
- how sure it is, and which documents disagree or are missing

Each decision is written to a **tamper-evident, hash-chained audit trail**. When the real outcome comes back, TrustChain **finds which evidence misled it** and **learns how much to trust each kind of document**.

![seal](frontend/logo.svg)

## Live app
- Website (Vercel): `https://<your-project>.vercel.app`
- API (Render): `https://<your-service>.onrender.com` (also serves the website as a backup)

## How a citizen uses it
1. **About you:** name, age, income, state, category, occupation and so on. The name stays in the visitor's browser only.
2. **Your documents:** a checklist of the documents that matter for *this* person (for example "Income certificate: checked by 750 schemes open to you"). They upload photos, PDFs or text files; photos are read by Gemini.
3. **Your profile:** every detail is marked *proven by a document*, *documents disagree*, *document is over 2 years old* or *only self-declared*, with what to upload to fix it.
4. **Your schemes:** every scheme open to them, with the decision, confidence and evidence. **Apply** records the decision in the audit trail.
5. **My applications:** each application with its status (recorded → approved / rejected by an officer) and what to do next.

The profile and applications are saved in the visitor's browser (no login), so they can come back later on the same device. **See a demo** fills a sample profile for judges.

## What's inside

```
backend/            FastAPI service (Python)
  main.py           all API endpoints; also serves the website
  rules.py          official eligibility text -> checkable rules, each linked to its source sentence
  evidence.py       facts with provenance (document, line, quote, issue date, how it was read)
  decision.py       trust-weighted evidence -> P(rule met) -> decision, conflicts, missing info
  ledger.py         hash-chained audit trail + integrity check
  learning.py       outcome feedback, error attribution, trust updates
  trust.py          Beta-distribution trust per source type
  simulate.py       learning test on real schemes with synthetic applicants
  llm.py            optional Gemini / Groq layer (reading photos, explanations in Indian languages)
  data/myscheme.csv 4,644 schemes
  samples/          three fictional demo citizens and their documents
frontend/           plain HTML/CSS/JS, no build step (deploys anywhere)
render.yaml         one-click Render deployment
```

## Run locally
```bash
pip install -r requirements.txt
uvicorn backend.main:app --reload
# open http://localhost:8000
```

## Deploy (free): GitHub → Render (backend) → Vercel (frontend)

```
Browser ──► Vercel (frontend/: HTML, CSS, JS) ──API calls──► Render (backend/: FastAPI + data)
```

**1. GitHub**
```bash
git init && git add . && git commit -m "TrustChain AI"
git branch -M main
git remote add origin https://github.com/<your-username>/trustchain-ai.git
git push -u origin main
```
Never commit `.env`. It is already in `.gitignore`.

**2. Render (backend)**
1. render.com → **New → Blueprint** → connect GitHub → pick `trustchain-ai`. Render reads `render.yaml`.
2. Optional: enter `GEMINI_API_KEY` / `GROQ_API_KEY` when asked.
3. Wait for "Live" (about 5 minutes). Open `https://<your-render-url>/api/health`; it should show `{"ok": true, "schemes": 4644}`.

**3. Point the frontend at Render**
In `frontend/config.js`, set `RENDER_BACKEND` to your Render URL (it is pre-set to `https://trustchain-ai.onrender.com`; Render may add a suffix if that name is taken). Commit and push.

**4. Vercel (frontend)**
1. vercel.com → **Add New → Project** → import `trustchain-ai`.
2. **Root Directory: `frontend`**, Framework Preset: **Other**, no build command → **Deploy**.
3. Your live site is `https://<project>.vercel.app`.

**5. Optional: lock the API to your site**
On Render → Environment, set `ALLOWED_ORIGINS` to your Vercel URL, e.g. `https://trustchain-ai.vercel.app`.

Notes on the free tiers:
- Render's free backend sleeps after ~15 minutes idle. The site starts waking it on page load and shows a "starting the server" message; the first request can take up to a minute. Open the site once before judging.
- Render's free disk is temporary, so the audit trail and learned trust reset when the service restarts. The demo flow rebuilds them in a minute.
- The Render URL also serves the full website by itself, as a backup link.

## Results (measured)
- **3,564 of 4,644 schemes (77%)** have checkable rules extracted from their official text, 10,648 rules in total. 281 organisation-only schemes are excluded for citizens.
- Hand-checked random sample of 40 rules: **33 correct (~83%)**. Rules that can't be checked automatically are listed for an official, never silently dropped.
- Screening one citizen against every scheme open to them (central + their state, ~600–1,100 schemes) takes **~0.2 s**.
- Learning test (5 seeds × 10 rounds × 200 applications on 163 real schemes, second-half averages):
  - wrong approvals fall from **5.9% to 3.0%**
  - accuracy rises from **93.3% to 95.7%**
  - trust in 3-year-old income certificates drops from **0.85 to about 0.02**, learned purely from outcomes

## Accessibility
- Hindi / English interface and a bigger-text mode
- Keyboard focus outlines, a skip link, labelled controls, and live regions for screen readers
- Works on phones; respects "reduce motion"
- Explanations of a decision in Hindi, Gujarati, Bengali, Marathi, Tamil or Telugu (needs a free Gemini or Groq key; without one, a plain English template is used)

## Demo walkthrough (about 3 minutes)
1. Open **See a demo** → **Ravi Patel**. The profile shows income as *documents disagree*; in *Your documents*, three income values appear, each with the exact line it was read from: the form says ₹1.5 L, a 2021 certificate (marked *old*) says ₹1.8 L, and the bank statement shows ₹3.1 L. A red note flags the disagreement.
2. **Check my schemes**: 1,119 schemes are checked in under a second. Choose *Needs review* and tick *Only where documents disagree*. Open a scheme to see the stamp, the rule-by-rule evidence, the official rule text and the evidence map.
3. Click **Issue decision**. The stamp lands and the record gets a hash linked to the previous one.
4. Switch to **Officer**:
   - **Audit trail**: *Try changing an old record* shows that the edit is detected.
   - **Close a case**: mark the case rejected with verified income ₹3,05,000. The form value and the old certificate are flagged as misleading, the bank statement as correct, and trust is updated.
   - **Learning test**: wrong approvals halve, and the trust line for old certificates drops.
5. Switch to **हिंदी** to show the full interface in Hindi.

## Disclosure
- **Scheme data:** scraped by me from the public myScheme portal (myscheme.gov.in) and cleaned for my earlier project *SarkariYojana AI*. Only the dataset is reused. The rule parser, evidence model, decision engine, audit ledger, learning loop, API and interface are new work for SNH'26.
- **Libraries:** FastAPI, Uvicorn, pandas, NumPy, scikit-learn (TF-IDF ranking), pypdf, requests.
- **Fonts:** Martel and Mukta (Google Fonts, SIL Open Font License).
- **Optional models:** Google Gemini API and Groq API, free tiers.
- **Demo data:** demo citizens are fictional. Learning-test applicants are synthetic; the schemes are real.
- AI-assisted development was used.

## Limitations
- The rule parser is pattern-based (~83% precise on the sample).
- Rules are combined as if independent.
- Learning is demonstrated in simulation because real approval records are not public; the same code learns from real outcomes entered by an officer.
- Bank-statement credits are used as a proxy for income.
