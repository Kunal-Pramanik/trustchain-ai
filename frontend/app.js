/* TrustChain AI — frontend (no framework, no build step). */
(() => {
const API = (window.TRUSTCHAIN_API || "").replace(/\/$/, "");
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const inr = v => "₹" + Math.round(+v).toLocaleString("en-IN");
const pct = v => Math.round(v * 100) + "%";
const icon = (id, cls = "") => `<svg class="${cls}" aria-hidden="true"><use href="#i-${id}"/></svg>`;
const reduceMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

const S = { lang: "en", name: "", photo: "", form: null, need: "", docs: {}, extra: [], facts: [], profileRows: [], conflicts: [],
            results: null, filter: "ELIGIBLE", onlyConflict: false, listQ: "", current: null, meta: null, persona: null,
            apps: [], page: "dashboard", step: 1, tab: "summary", explain: {} };

/* ================ saved profile (this browser only) */
const KEY = "trustchain.profile.v1";
function save() {
  try { localStorage.setItem(KEY, JSON.stringify({ v: 1, name: S.name, photo: S.photo, form: S.form, need: S.need, docs: S.docs, extra: S.extra, apps: S.apps })); }
  catch { /* private mode or storage full: the app still works, it just won't remember */ }
}
function loadSaved() {
  try { const d = JSON.parse(localStorage.getItem(KEY) || "null"); return d && d.v === 1 ? d : null; } catch { return null; }
}

/* ================================================================== text (English here, Hindi in i18n.js) */
const EN = {
  photo_saved: "Photo saved ({kb} KB)", photo_type: "Please choose a JPG, PNG or WebP image.",
  photo_big: "This file is over 5 MB. Please choose a smaller photo.",
  ELIGIBLE: "Eligible", "NEEDS REVIEW": "Needs review", "NOT ELIGIBLE": "Not eligible",
  checked: "Checked {n} schemes for {state} and the central government: {e} look eligible, {r} need a document or a check, {x} don't match.",
  disagree: "These documents disagree", provide: "Provide", official: "Official rule",
  met: "Met", not_met: "Not met", conflict: "Documents disagree", missing: "No evidence",
  manual: "Conditions an official must check by hand", loading: "Checking…", none: "No schemes in this group.",
  stale: "old", self: "self-declared", says: "says", yes: "yes", no: "no", weight: "weight",
  st_verified: "Proven by a document", st_conflict: "Documents disagree", st_old_document: "Document is over 2 years old",
  st_self_declared: "Only self-declared", st_missing: "Not given", to_verify: "To prove it, add",
  checklist_hint: "{n} schemes in {state} and the central government are open to you. These are the documents they check.",
  proves: "Proves", used_by: "checked by {n} schemes", have: "Added", not_yet: "Not added",
  welcome_t: "Welcome back, {name}", dash_new: "Find the government schemes you qualify for",
  k_checked: "Schemes checked", k_elig: "Look eligible", k_review: "Need a document or check", k_apps: "Applications",
  k_checked_s: "central + {state}", k_elig_s: "all checkable rules met", k_review_s: "reasons shown for each", k_apps_s: "recorded in the audit trail",
  top_elig: "Best matches for you", view_all: "View all schemes", strength: "Profile strength",
  strength_s: "{a} of {b} details proven by a document", next_best: "Your next best step", improve: "Improve my profile",
  recent: "Recent activity in the audit trail", no_recent: "No decisions recorded yet.",
  start_h: "Three steps to your schemes", start_1: "Tell us about yourself", start_2: "Add your documents (photos, PDFs or text)", start_3: "See every scheme you qualify for, with the reasons",
  tab_summary: "Summary", tab_elig: "Eligibility check", tab_evidence: "Evidence", tab_conflicts: "Conflicts", tab_audit: "Audit record", tab_whatif: "What-if",
  final: "Final decision", conf: "Chance of being eligible", vstatus: "Verification status",
  vs_ok: "All checked details proven", vs_conf: "Documents disagree", vs_missing: "Proof missing", vs_self: "Needs documents", vs_manual: "Some conditions need an official",
  breakdown: "Eligibility breakdown", explanation: "Decision explanation", key_ev: "Key evidence used",
  explainbtn: "Explain in simple words", in: "Language", applicant: "Applicant", category: "Category", state: "State", checked_on: "Checked on",
  scheme_details: "Scheme details", benefits: "Benefits", how_apply: "How to apply", timeline: "Decision timeline",
  tl_facts: "Documents read and facts extracted", tl_rules: "Eligibility rules evaluated", tl_decision: "Decision generated",
  tl_recorded: "Recorded in the audit trail as entry #{seq}", tl_not_recorded: "Not recorded yet: choose Apply to record it",
  method: "How this decision was made", m_engine: "Decision engine", m_engine_v: "Rules + trust-weighted evidence (no black-box model)",
  m_rules: "Rules", m_rules_v: "Parsed from the official scheme text, each linked to its sentence", m_trust: "Document trust", m_trust_v: "Learned from real outcomes",
  m_explain: "Explanations", m_explain_v: "Gemini or Groq when available, otherwise a template", m_audit: "Audit", m_audit_v: "SHA-256 hash chain",
  m_data: "Data", m_data_v: "4,644 schemes from the public myScheme portal",
  no_conflicts: "No disagreements between your documents for this scheme.", missing_h: "Missing information", conflicts_h: "Documents that disagree",
  graph: "Evidence map", trace: "Machine-readable decision (JSON)", not_recorded: "This decision is not in the audit trail yet.",
  recorded_h: "Recorded in the audit trail", whatif_go: "Open the what-if simulator for this scheme",
  whatif_text: "See what TrustChain would learn if the department verified a detail of this application.",
  issue: "Apply and record the decision", applied: "Applied ✓", issued: "Recorded as entry #{seq}",
  applied_on: "Applied on", record: "audit record", st_recorded: "Recorded, waiting for the department", st_approved: "Approved", st_rejected: "Rejected",
  st_not_found: "Record not on the server any more (it was restarted)", next_steps: "What to do next", official_checks: "An official will also check",
  no_blockers: "Nothing is missing. Submit your application through the official process.", view_decision: "View decision", remove: "Remove",
  no_apps: "No applications yet. Open a scheme and choose Apply.", confirm_reset: "Delete your saved profile, documents and applications from this browser?",
  need_profile: "Create your profile first to see this page.", go_profile: "Go to my profile",
  // trust page
  p1_text: "{f} facts were read from {d} documents and your form. Each one keeps the document, the line and the exact words it came from, so anyone can check it.",
  p1_rule: "The rules have receipts too: every check points to the sentence in the official scheme text it came from.", example_receipt: "Example receipt",
  p2_text: "TrustChain checked {n} schemes. Instead of a yes or no, each one has a probability, and it only says Eligible when the evidence is strong and agrees.",
  p2_chart: "How many schemes got each chance of eligibility (red: not eligible, yellow: needs review, green: eligible)",
  p2_review: "{n} schemes need review. It does not guess; it tells you why:",
  why_conflict: "because your documents disagree", why_missing: "because a detail has no evidence at all",
  why_self: "because a detail is only self-declared", why_coverage: "because most of the official conditions need a human check",
  p3_text: "Every decision is written into a chain. Each entry contains the fingerprint (SHA-256 hash) of the one before it, so changing any past decision breaks the chain from that point on.",
  chain_ok: "The record is intact ({n} checked)", chain_bad: "The record was changed", tamper: "Try changing an old record",
  p3_empty: "No decisions recorded yet. Open a scheme and choose Apply to create the first entry.",
  tamper_caught: "Change detected", tamper_detail: "On a copy of the record, entry #{seq} was changed from “{from}” to “{to}”. The check caught it at once. The real record is untouched.",
  p4_text: "When the department's real decision comes back, TrustChain compares it with its prediction, works out which document misled it, and changes how much it trusts that kind of document. Try it: pick what the department verified.",
  wi_scheme: "Scheme", wi_attr: "Detail the department verified", wi_value: "Value it found", wi_other: "Another value",
  wi_repeat: "As if this happened in how many similar cases", wi_run: "Show what TrustChain learns", wi_need_value: "Enter the value the department found.", as_in: "as in",
  dep_approved: "approved", dep_rejected: "rejected",
  story1: "The department {dep} it. TrustChain had predicted {pred} ({p}).", story_right: "The prediction was right.", story_wrong: "The prediction was wrong.",
  story2: "It checks every document against what was verified:", story3: "It adjusts how much it trusts each kind of document:",
  story3n: "After {n} similar cases like this, it adjusts how much it trusts each kind of document:",
  story4: "The same case decided again with the new trust: {b} ({bp}) becomes {a} ({ap}).",
  sandbox_note: "This is a simulation on a copy of the trust values, so nothing permanent changed. Real trust only changes when an officer closes a real case.",
  misleading: "Misleading", correct: "Correct", source: "Document", claimed: "It said", verdict: "Verdict", before: "Trust before", after: "Trust after",
  nav_ask: "Ask TrustChain", ask_busy: "Investigating…",ask_nudge: "Questions about these results? Ask TrustChain.",
  ask_s1: "Which scheme should I apply for first?", ask_s2: "What documents am I missing?", ask_s3: "Why do some schemes need review?",
  ask_check: "Claim check: {v} of {c} sentences verified against the tool results.", ask_removed: "Removed because they were not supported by the tools",
  ask_repaired: "The agent's first answer failed the check and was rewritten.", ask_trace: "How the agent worked it out ({n} steps)",
  ask_record: "Saved in the audit trail as entry #{seq}", ask_fallback: "The AI is unavailable right now, so TrustChain followed a fixed plan instead.",
  ask_raw: "Tool result", ask_thought: "Why", ask_calls: "{n} LLM call(s) · {s} s",
  tool_get_profile: "Read your profile", tool_search_schemes: "Searched all schemes", tool_find_scheme: "Looked up a scheme",
  tool_get_decision: "Checked a decision", tool_missing_documents: "Listed missing documents",
  lab_line_h: "Tested at scale", lab_line: "On {s} real schemes with thousands of simulated applications, learning cut wrong approvals from {b}% to {a}%, and trust in income certificates over two years old fell to {o}.",
};
const t = (k, vars = {}) => {
  let s = (S.lang === "hi" && I18N.hi[k]) || EN[k] || k;
  for (const [a, b] of Object.entries(vars)) s = s.replaceAll("{" + a + "}", b);
  return s;
};
function applyI18n() {
  document.documentElement.lang = S.lang;
  $$("[data-i18n]").forEach(el => {
    if (!el.dataset.en) el.dataset.en = el.textContent;
    el.textContent = S.lang === "hi" && I18N.hi[el.dataset.i18n] ? I18N.hi[el.dataset.i18n] : el.dataset.en;
  });
  $$("[data-i18n-ph]").forEach(el => {
    if (!el.dataset.enph) el.dataset.enph = el.placeholder;
    el.placeholder = S.lang === "hi" && I18N.hi[el.dataset.i18nPh] ? I18N.hi[el.dataset.i18nPh] : el.dataset.enph;
  });
  rerenderPage();
}

/* ================================================================== API */
let wakeTimer;
async function api(path, opts = {}) {
  clearTimeout(wakeTimer);
  wakeTimer = setTimeout(() => $("#wake").hidden = false, 3500);
  try {
    const r = await fetch(API + path, { headers: opts.body && !(opts.body instanceof FormData) ? { "Content-Type": "application/json" } : {}, ...opts });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.detail || `Request failed (${r.status})`);
    return data;
  } finally {
    clearTimeout(wakeTimer);
    $("#wake").hidden = true;
  }
}
const post = (p, body) => api(p, { method: "POST", body: JSON.stringify(body) });

/* ============= navigation */
const NEEDS_PROFILE = ["schemes", "decision", "trust", "ask"];
async function showPage(p, opts = {}) {
  if (NEEDS_PROFILE.includes(p) && !S.form) p = "profile";
  S.page = p;
  $$(".page").forEach(s => s.hidden = s.dataset.view !== p);
  const navKey = p === "decision" ? "schemes" : p;
  $$(".nav").forEach(b => { const on = b.dataset.page === navKey; b.classList.toggle("is-on", on); on ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current"); });
  closeMenu();
  if (!opts.keepScroll) window.scrollTo({ top: 0, behavior: reduceMotion() ? "auto" : "smooth" });
  if (p === "dashboard") renderDashboard();
  if (p === "profile") goStep(S.step || 1);
  if (p === "schemes") { if (!S.results) await screen(); renderSchemes(); }
  if (p === "apps") renderApps();
  if (p === "trust") { if (!S.results) await screen(); renderTrust(); }
  if (p === "audit") loadChain();
  if (p === "ask") renderAsk();
  updateAskFab();
  if (p === "schemes") nudgeAsk();
  if (p === "close") loadClose();
  if (p === "lab" && !$("#lab-out").innerHTML) runLab();
}
function rerenderPage() {
  updateBadges();
  if (S.page === "dashboard") renderDashboard();
  if (S.page === "schemes" && S.results) renderSchemes();
  if (S.page === "decision" && S.current) renderDecision(S.current);
  if (S.page === "profile" && S.profileRows.length) renderProfile(S.profileRows);
  if (S.page === "apps") renderApps();
  if (S.page === "trust" && S.results) renderTrust();
  if (S.page === "ask") renderAsk();
}
document.addEventListener("click", e => {
  const b = e.target.closest("[data-page]");
  if (b) { e.preventDefault(); showPage(b.dataset.page); }
});
$("#menu-btn").onclick = () => {
  const open = !$("#side").classList.contains("open");
  $("#side").classList.toggle("open", open);
  $("#menu-btn").setAttribute("aria-expanded", open);
};
function closeMenu() { $("#side").classList.remove("open"); $("#menu-btn").setAttribute("aria-expanded", "false"); }
document.addEventListener("keydown", e => { if (e.key === "Escape") closeMenu(); });

$$("[data-lang]").forEach(b => b.onclick = () => {
  S.lang = b.dataset.lang;
  $$("[data-lang]").forEach(x => { x.classList.toggle("is-on", x === b); x.setAttribute("aria-pressed", x === b); });
  applyI18n();
});
$("#textsize").onclick = e => {
  const on = document.documentElement.classList.toggle("big");
  e.currentTarget.setAttribute("aria-pressed", on);
};
$("#search").onsubmit = async e => {
  e.preventDefault();
  const q = $("#search-q").value.trim();
  if (!q) return;
  await showPage("rules");
  $("#scheme-q").value = q;
  searchSchemes(q);
};

/* ============ profile: steps 1-3 */
function goStep(n) {
  S.step = n;
  [1, 2, 3].forEach(i => $("#step" + i).hidden = i !== n);
  $$(".step").forEach(b => {
    const i = +b.dataset.step;
    b.classList.toggle("is-on", i === n);
    b.classList.toggle("done", i < n);
    i === n ? b.setAttribute("aria-current", "step") : b.removeAttribute("aria-current");
  });
}
async function openStep(n) {
  if (n >= 2 && !FORM.reportValidity()) { goStep(1); return; }
  if (n >= 2) readForm();
  if (n >= 2) await refreshFacts();
  if (n === 2) await loadChecklist();
  goStep(n);
}
$$(".step").forEach(b => b.onclick = () => openStep(+b.dataset.step));
$$("[data-step-go]").forEach(b => b.onclick = () => openStep(+b.dataset.stepGo));

const FORM = $("#step1");
const DEFAULT_FORM = { age: "", gender: "female", annual_income: "", state: "Gujarat", caste: "General", bpl: false, disability: 0, occupation: "unemployed", marital: "single" };
function writeForm(f, need) {
  for (const [k, v] of Object.entries(f)) {
    const el = FORM.elements[k];
    if (!el) continue;
    if (el.type === "checkbox") el.checked = !!v; else el.value = v;
  }
  FORM.elements.need.value = need || "";
  FORM.elements.name.value = S.name || "";
}
function readForm() {
  const e = FORM.elements;
  const f = { age: +e.age.value || 0, gender: e.gender.value, annual_income: +e.annual_income.value || 0, state: e.state.value,
              caste: e.caste.value, bpl: e.bpl.checked, disability: +e.disability.value || 0, occupation: e.occupation.value, marital: e.marital.value };
  if (JSON.stringify(f) !== JSON.stringify(S.form) || e.need.value !== S.need) S.results = null;  // details changed: screen again
  S.form = f; S.need = e.need.value; S.name = e.name.value.trim();
  save(); updateIdentity();
}
/* profile photo: shrunk in the browser to 96 x 96 and kept only in localStorage (no API, no server) */
const PHOTO_MAX_MB = 5, PHOTO_PX = 96;
$("#photo").onchange = async e => {
  const file = e.target.files[0], msg = $("#photo-msg");
  e.target.value = "";
  if (!file) return;
  msg.className = "err";
  if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) { msg.textContent = t("photo_type"); return; }
  if (file.size > PHOTO_MAX_MB * 1024 * 1024) { msg.textContent = t("photo_big"); return; }
  try {
    const img = await createImageBitmap(file);
    const side = Math.min(img.width, img.height);  // centre square crop
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = PHOTO_PX;
    canvas.getContext("2d").drawImage(img, (img.width - side) / 2, (img.height - side) / 2, side, side, 0, 0, PHOTO_PX, PHOTO_PX);
    S.photo = canvas.toDataURL("image/jpeg", 0.85);
    save(); updateIdentity();
    msg.className = "ok";
    msg.textContent = t("photo_saved", { kb: Math.max(1, Math.round(S.photo.length * 3 / 4 / 1024)) });
  } catch { msg.textContent = t("photo_type"); }
};
$("#photo-remove").onclick = () => { S.photo = ""; save(); updateIdentity(); $("#photo-msg").textContent = ""; };

FORM.onsubmit = async ev => { ev.preventDefault(); await openStep(2); };
FORM.elements.name.addEventListener("input", () => { S.name = FORM.elements.name.value.trim(); updateIdentity(); });
$("#screen-btn").onclick = async () => { S.results = null; await showPage("schemes"); };

function renderDocs() {
  const names = Object.keys(S.docs);
  const fromUploads = [...new Set(S.extra.map(f => f.document))];
  $("#doc-list").innerHTML = names.map(n => `<div class="doc" tabindex="0"><b>${esc(n)}</b>${esc(S.docs[n])}</div>`).join("") +
    fromUploads.map(n => `<div class="doc"><b>${esc(n)}</b>${esc(S.extra.filter(f => f.document === n).map(f => f.attribute_label + ": " + f.value).join("\n"))}</div>`).join("");
}
$("#file").onchange = async ev => {
  const msg = $("#upload-msg");
  for (const file of ev.target.files) {
    msg.innerHTML = `<div class="note warn">${esc(file.name)}: ${t("loading")}</div>`;
    try {
      if (file.name.toLowerCase().endsWith(".txt")) {
        S.docs[file.name] = await file.text();
        msg.innerHTML = `<div class="note ok">${esc(file.name)} ✓</div>`;
      } else {
        const fd = new FormData(); fd.append("file", file);
        const r = await api("/api/upload", { method: "POST", body: fd });
        S.extra.push(...r.facts);
        msg.innerHTML = `<div class="note ok">${esc(file.name)}: ${r.facts.length} fact(s) read</div>`;
      }
    } catch (e) { msg.innerHTML = `<div class="note">${esc(e.message)}</div>`; }
  }
  ev.target.value = "";
  S.results = null;
  save(); renderDocs(); await refreshFacts(); await loadChecklist();
};

function markQuote(f) {
  const q = esc(f.quote), v = f.value;
  if (typeof v === "number") return q.replace(/\d[\d,]*(?:\.\d+)?/g, m => Math.round(parseFloat(m.replace(/,/g, ""))) === Math.round(v) ? `<mark>${m}</mark>` : m);
  if (typeof v === "string" && v.length > 1) {
    const i = q.toLowerCase().indexOf(v.toLowerCase());
    if (i >= 0) return q.slice(0, i) + "<mark>" + q.slice(i, i + v.length) + "</mark>" + q.slice(i + v.length);
  }
  return q;
}
const fmtVal = (attr, v) => attr === "annual_income" ? inr(v) : (typeof v === "boolean" ? (v ? t("yes") : t("no")) : esc(v));

async function refreshFacts() {
  if (!S.form) readForm();
  const r = await post("/api/facts", { form: S.form, docs: S.docs, extra_facts: S.extra });
  S.facts = r.facts; S.profileRows = r.profile; S.conflicts = r.conflicts;
  $("#conflicts").innerHTML = r.conflicts.map(c => `<div class="note"><b>${t("disagree")}</b>${esc(c.summary)}</div>`).join("");
  renderProfile(r.profile);
  const rows = [...r.facts].sort((a, b) => a.attribute.localeCompare(b.attribute) || (a.source_type === "self_declared") - (b.source_type === "self_declared"));
  $("#facts").innerHTML = rows.map(f => `
    <div class="fact">
      <div class="attr">${esc(f.attribute_label)}</div>
      <div class="val">${fmtVal(f.attribute, f.value)}</div>
      <div class="quote">“${markQuote(f)}”
        <span class="src">${esc(f.source_label)} · ${esc(f.document)}, ${esc(f.location)}${f.issued ? " · " + esc(f.issued) : ""}
          ${f.stale ? `<span class="tag stale">${t("stale")}</span>` : ""}${f.source_type === "self_declared" ? `<span class="tag self">${t("self")}</span>` : ""}</span>
      </div>
    </div>`).join("");
}

const BADGE = { verified: "check", conflict: "alert", old_document: "clock", self_declared: "user", missing: "x" };
function renderProfile(rows) {
  $("#prof-name").textContent = S.name ? ": " + S.name : "";
  $("#profile").innerHTML = rows.map(p => `
    <div class="prow">
      <div class="plabel">${esc(p.label)}</div>
      <div class="pval">${p.value == null ? "—" : fmtVal(p.attribute, p.value)}</div>
      <div><span class="badge ${p.status}">${icon(BADGE[p.status])} ${t("st_" + p.status)}</span>
        ${p.sources.length ? `<span class="src">${esc(p.sources.join(", "))}</span>` : ""}
        ${p.provide.length && p.status !== "missing" ? `<span class="src">${t("to_verify")}: ${esc(p.provide.join(" / "))}</span>` : ""}</div>
    </div>`).join("");
}
async function loadChecklist() {
  if (!S.facts.length) return;
  const r = await post("/api/checklist", { facts: S.facts });
  $("#checklist-hint").textContent = t("checklist_hint", { n: r.schemes_open.toLocaleString("en-IN"), state: r.state || "" });
  $("#checklist").innerHTML = r.documents.map(d => `
    <li class="${d.have ? "have" : ""}"><span class="tick" aria-hidden="true">${d.have ? "✓" : "+"}</span>
      <span><b>${esc(d.label)}</b><span class="src">${t("proves")}: ${esc(d.proves.join(", "))} · ${t("used_by", { n: d.schemes })}</span></span>
      <span class="state">${d.have ? t("have") : t("not_yet")}</span></li>`).join("");
}

/* =========== identity, demo, start over */
function updateIdentity() {
  const initials = (S.name || "").split(/\s+/).filter(Boolean).slice(0, 2).map(w => w[0].toUpperCase()).join("") || "?";
  // the photo (if any) replaces the initials in the top-right circle and in the preview
  const face = S.photo ? `<img src="${S.photo}" alt="">` : esc(initials);
  $("#avatar").innerHTML = face;
  $("#photo-prev").innerHTML = S.photo ? face : esc(initials === "?" ? "" : initials);
  $("#photo-remove").hidden = !S.photo;
  $("#avatar").title = S.name || "";
  $("#startover").hidden = !S.form;
}
function updateBadges() {
  $("#apps-count").textContent = S.apps.length || "";
  $("#nav-elig").textContent = S.results ? (S.results.counts.ELIGIBLE || "") : "";
}
async function loadPersona(p, btn) {
  S.persona = p.name; S.name = p.name.split(" — ")[0] + " (demo)"; S.photo = ""; S.form = { ...p.form }; S.need = p.need;
  S.docs = { ...p.docs }; S.extra = []; S.apps = []; S.results = null; S.current = null;
  $$(".persona").forEach(x => x.classList.toggle("is-on", x === btn));
  writeForm(p.form, p.need); renderDocs(); save(); updateIdentity(); updateBadges();
  await refreshFacts();
  S.step = 3; await showPage("profile");
}
$("#startover").onclick = () => {
  if (!window.confirm(t("confirm_reset"))) return;
  try { localStorage.removeItem(KEY); } catch { /* ignore */ }
  Object.assign(S, { name: "", photo: "", form: null, need: "", docs: {}, extra: [], facts: [], profileRows: [], results: null, current: null, persona: null, apps: [] });
  writeForm(DEFAULT_FORM, ""); renderDocs(); updateIdentity(); updateBadges();
  $$(".persona").forEach(x => x.classList.remove("is-on"));
  S.step = 1; showPage("profile");
};

/* ======== dashboard */
function renderDashboard() {
  $("#dash-title").textContent = S.form && S.name ? t("welcome_t", { name: S.name }) : t("dash_new");
  $("#dash-cta").hidden = !!S.form;
  if (!S.form) {
    $("#dash-body").innerHTML = `<div class="card welcome-card"><div>
      <h2 class="cardtitle">${icon("sparkle")}${t("start_h")}</h2>
      <ol class="steps-mini"><li><span class="n">1</span>${t("start_1")}</li><li><span class="n">2</span>${t("start_2")}</li><li><span class="n">3</span>${t("start_3")}</li></ol></div>
      </div>`;
    return;
  }
  const c = S.results ? S.results.counts : {};
  const rows = S.profileRows || [];
  const proven = rows.filter(r => r.status === "verified").length;
  const kpi = (ic, cls, big, label, sub) => `<div class="kpi"><span class="ic ${cls}">${icon(ic)}</span><div><p>${label}</p><div class="big">${big}</div><p>${sub}</p></div></div>`;
  const top = S.results ? S.results.decisions.filter(d => d.decision === "ELIGIBLE").slice(0, 6) : [];
  const weakest = rows.find(r => r.status === "conflict") || rows.find(r => r.status === "old_document") || rows.find(r => r.status === "self_declared" && r.provide.length);
  $("#dash-body").innerHTML = `
    <div class="kpis">
      ${kpi("list", "", S.results ? S.results.count.toLocaleString("en-IN") : "—", t("k_checked"), S.results ? t("k_checked_s", { state: esc(S.results.state || "") }) : "")}
      ${kpi("check", "g", c.ELIGIBLE ?? "—", t("k_elig"), t("k_elig_s"))}
      ${kpi("alert", "y", c["NEEDS REVIEW"] ?? "—", t("k_review"), t("k_review_s"))}
      ${kpi("file", "", S.apps.length, t("k_apps"), t("k_apps_s"))}
    </div>
    <div class="dash-grid">
      <div class="card">
        <h2 class="cardtitle">${icon("check")}${t("top_elig")}</h2>
        ${top.length ? `<ul class="toplist">${top.map(d => `<li><button type="button" data-open="${d.scheme_id}">${esc(d.name)}<small>${esc(d.level)}</small></button>
          <span><span class="cbar"><span style="width:${pct(d.p)};background:var(--green)"></span></span>${pct(d.p)}</span></li>`).join("")}</ul>` : `<p class="hint">${t("none")}</p>`}
        <div class="actions left" style="margin:1rem 0 0"><button type="button" class="btn ghost" data-page="schemes">${t("view_all")}</button></div>
      </div>
      <div>
        <div class="card">
          <h2 class="cardtitle">${icon("shield")}${t("strength")}</h2>
          <div class="meter" role="img" aria-label="${t("strength_s", { a: proven, b: rows.length })}"><span style="width:${rows.length ? pct(proven / rows.length) : 0}"></span></div>
          <p class="hint">${t("strength_s", { a: proven, b: rows.length })}</p>
          ${weakest ? `<p><b>${t("next_best")}:</b> ${esc(weakest.label)}: ${t("st_" + weakest.status)}${weakest.provide.length ? ". " + t("to_verify") + " " + esc(weakest.provide[0]) : ""}.</p>` : ""}
          <button type="button" class="btn ghost" data-page="profile">${t("improve")}</button>
        </div>
        <div class="card"><h2 class="cardtitle">${icon("clock")}${t("recent")}</h2><ul class="timeline" id="dash-recent"><li class="pending">${t("loading")}</li></ul></div>
      </div>
    </div>`;
  $$("#dash-body [data-open]").forEach(b => b.onclick = () => openScheme(+b.dataset.open));
  api("/api/ledger").then(recs => {
    const el = $("#dash-recent");
    if (!el) return;
    el.innerHTML = recs.length ? recs.slice(-5).reverse().map(r => `<li><time>${esc(r.ts.replace("T", " ").slice(0, 16))} UTC · #${r.seq}</time>${esc(r.subject)}: ${esc(r.summary)}</li>`).join("")
      : `<li class="pending">${t("no_recent")}</li>`;
  }).catch(() => {});
  if (!S.results) screen().then(() => S.page === "dashboard" && renderDashboard()).catch(() => {});
}

/* ======== schemes list */
async function screen() {
  if (!S.facts.length) await refreshFacts();
  S.results = await post("/api/screen", { facts: S.facts, need: S.need, case_id: S.persona });
  updateBadges();
  return S.results;
}
function renderSchemes() {
  const c = S.results.counts;
  $("#summary").innerHTML = t("checked", { n: `<b>${S.results.count.toLocaleString("en-IN")}</b>`, state: esc(S.results.state || ""),
    e: `<b>${c.ELIGIBLE || 0}</b>`, r: `<b>${c["NEEDS REVIEW"] || 0}</b>`, x: `<b>${c["NOT ELIGIBLE"] || 0}</b>` });
  $$(".chip[data-filter]").forEach(ch => { ch.textContent = t(ch.dataset.filter) + ` (${c[ch.dataset.filter] || 0})`; ch.classList.toggle("is-on", ch.dataset.filter === S.filter); });
  const q = S.listQ.toLowerCase();
  const list = S.results.decisions.filter(d => d.decision === S.filter && (!S.onlyConflict || d.conflict) && (!q || d.name.toLowerCase().includes(q))).slice(0, 150);
  const colr = d => d.decision === "ELIGIBLE" ? "var(--green)" : d.decision === "NOT ELIGIBLE" ? "var(--red)" : "var(--turmeric)";
  $("#scheme-rows").innerHTML = list.length ? list.map(d => `
    <tr data-sid="${d.scheme_id}">
      <td><button type="button" class="sname" data-sid="${d.scheme_id}">${esc(d.name)}</button></td>
      <td>${esc(d.level)}</td>
      <td><span class="badge ${d.decision.split(" ")[0]}">${t(d.decision)}</span></td>
      <td><span class="cbar"><span style="width:${pct(d.p)};background:${colr(d)}"></span></span>${pct(d.p)}</td>
      <td><span class="flagset">${d.conflict ? `<span class="flag c">${t("conflict")}</span>` : ""}${d.missing.length ? `<span class="flag">${t("missing")}</span>` : ""}${d.unverified.length ? `<span class="flag">${t("self")}</span>` : ""}</span></td>
    </tr>`).join("") : `<tr><td colspan="5" class="hint">${t("none")}</td></tr>`;
  $$("#scheme-rows tr[data-sid]").forEach(r => r.onclick = () => openScheme(+r.dataset.sid));
}
$$(".chip[data-filter]").forEach(ch => ch.onclick = () => { S.filter = ch.dataset.filter; renderSchemes(); });
$("#only-conflict").onchange = e => { S.onlyConflict = e.target.checked; renderSchemes(); };
$("#list-q").oninput = e => { S.listQ = e.target.value; renderSchemes(); };

/* ========= decision analysis */
async function openScheme(sid) {
  const d = await post("/api/decision", { scheme_id: sid, facts: S.facts, case_id: S.persona });
  S.current = d; S.tab = "summary";
  const app = S.apps.find(a => a.scheme_id === sid);
  S.current._record = app ? { seq: app.seq, hash: app.hash } : null;
  await showPage("decision");
  renderDecision(d);
}
const docLabel = f => (S.meta?.doc_types?.[f.source_type] || f.source_type);
const isStale = f => (f.source_key || "").includes("stale") || !!f.stale;
const attrLabel = a => S.meta?.attributes?.[a] || a;
const srcLabel = v => (S.meta?.doc_types?.[v.source] || v.source) + (v.source_key.includes("stale") ? ` (${t("stale")})` : "");
const ATTR_ICON = { annual_income: "bank", age: "user", gender: "user", state: "home", caste: "user", bpl: "file", disability: "shield", occupation: "file", marital: "user" };

function verification(d) {
  const crit = d.groups.flatMap(g => g.criteria);
  if (crit.some(c => c.status === "conflict")) return ["vs_conf", "conflict", "alert"];
  if (d.missing_information.length) return ["vs_missing", "missing", "x"];
  if (d.unverified_attributes.length) return ["vs_self", "self_declared", "user"];
  if (d.manual_checks.length) return ["vs_manual", "self_declared", "clock"];
  return ["vs_ok", "verified", "shield"];
}

function renderDecision(d, thunk) {
  const cls = d.decision.split(" ")[0];
  const color = cls === "ELIGIBLE" ? "var(--green)" : cls === "NOT" ? "var(--red)" : "var(--turmeric)";
  const [vk, vcls, vic] = verification(d);
  const applied = S.apps.some(a => a.scheme_id === d.scheme.id);
  $("#issue-btn").disabled = applied;
  $("#issue-btn span").textContent = applied ? t("applied") : t("issue");
  const tabs = [["summary", "chat"], ["elig", "check"], ["evidence", "file"], ["conflicts", "alert"], ["audit", "clock"], ["whatif", "sliders"]];
  $("#dec-main").innerHTML = `
    <div class="card">
      <div class="dec-head"><span class="ic">${icon("bank")}</span>
        <div><h2>${esc(d.scheme.name)}</h2><span class="hint">${esc(String(d.scheme.category || "").replace(/[\[\]']/g, ""))}</span></div></div>
      <div class="dec-meta">
        <div>${t("applicant")}<b>${esc(S.name || "—")}</b></div>
        <div>${t("state")}<b>${esc(S.form?.state || "—")}</b></div>
        <div>${t("category")}<b>${esc(d.scheme.level)}</b></div>
        <div>${t("checked_on")}<b>${esc(d.timestamp.slice(0, 10))}</b></div>
      </div>
    </div>
    <div class="card sumbar ${cls}">
      <div><p>${t("final")}</p><span class="bigbadge ${cls}${thunk ? " thunk" : ""}"><span class="dot">${icon(cls === "ELIGIBLE" ? "check" : cls === "NOT" ? "x" : "alert")}</span>${t(d.decision)}</span></div>
      <div><p>${t("conf")}</p><div class="score">${pct(d.p_eligible)}</div><div class="scorebar"><span style="width:${pct(d.p_eligible)};background:${color}"></span></div></div>
      <div><p>${t("vstatus")}</p><span class="badge ${vcls}">${icon(vic)} ${t(vk)}</span></div>
    </div>
    <div class="card">
      <div class="tabs" role="tablist">${tabs.map(([k, ic]) => `<button type="button" role="tab" class="tab${S.tab === k ? " is-on" : ""}" aria-selected="${S.tab === k}" data-tab="${k}">${icon(ic)}${t("tab_" + k)}</button>`).join("")}</div>
      <div id="tabpanel" role="tabpanel"></div>
    </div>`;
  $$(".tab").forEach(b => b.onclick = () => { S.tab = b.dataset.tab; renderDecision(S.current); });
  renderTab(d);
  renderRail(d);
}

function critRows(d) {
  return d.groups.flatMap(g => g.criteria).map(c => `
    <div class="crit"><span class="ic">${icon(ATTR_ICON[c.attribute] || "file")}</span>
      <div><div class="crit-top"><b>${esc(c.rule)}</b>
        <span class="badge ${c.status}">${icon(c.status === "met" ? "check" : c.status === "conflict" ? "alert" : "x")} ${t(c.status)}</span></div>
        <small>“${esc(c.rule_source.sentence.slice(0, 110))}${c.rule_source.sentence.length > 110 ? "…" : ""}”</small></div></div>`).join("")
    || `<p class="hint">No rule in the official text could be checked automatically.</p>`;
}

function renderTab(d) {
  const P = $("#tabpanel");
  if (S.tab === "summary") {
    const conflictIds = new Set(d.conflicts.flatMap(c => c.facts));
    // one card per document, showing the fact that matters most: a disputed one first, then anything but state
    const rank = f => conflictIds.has(f.fact_id) ? 0 : f.attribute === "state" ? 2 : 1;
    const usedDocs = [...d.facts_used.filter(f => f.source_type !== "self_declared")].sort((x, y) => rank(x) - rank(y))
      .filter((f, i, arr) => arr.findIndex(g => g.document === f.document) === i);
    P.innerHTML = `<div class="two">
      <div><h3 class="cardtitle">${icon("list")}${t("breakdown")}</h3>${critRows(d)}</div>
      <div><h3 class="cardtitle">${icon("chat")}${t("explanation")}</h3>
        <div class="explainbox" id="explain-out">${esc(S.explain[d.decision_id] || d.reasons.join("\n") || t("no_blockers"))}</div>
        <div class="actions left" style="margin:.7rem 0 0">
          <label class="inline">${t("in")}<select id="exp-lang"><option>English</option><option>Hindi</option><option>Gujarati</option><option>Bengali</option><option>Marathi</option><option>Tamil</option><option>Telugu</option></select></label>
          <button type="button" class="btn ghost" id="explain-btn">${t("explainbtn")}</button></div>
        <p class="hint" id="explain-how"></p>
        <h3 class="cardtitle">${icon("file")}${t("key_ev")}</h3>
        <div class="evcards">${usedDocs.map(f => {
          const bad = d.facts_used.some(x => x.document === f.document && conflictIds.has(x.fact_id));
          return `<div class="evcard"><span class="ok ${bad ? "bad" : isStale(f) ? "old" : ""}">${icon(bad ? "alert" : isStale(f) ? "clock" : "check")}</span>${icon("file")}
            <b>${esc(docLabel(f))}</b><small>${fmtVal(f.attribute, f.value)}${isStale(f) ? " · " + t("stale") : ""}</small></div>`;
        }).join("") || `<p class="hint">${t("st_self_declared")}</p>`}</div>
      </div></div>`;
    $("#exp-lang").value = S.lang === "hi" ? "Hindi" : "English";
    $("#explain-btn").onclick = async e => {
      const btn = e.currentTarget; btn.disabled = true;
      $("#explain-out").textContent = t("loading");
      try {
        const r = await post("/api/explain", { decision: S.current, language: $("#exp-lang").value });
        S.explain[d.decision_id] = r.text;
        $("#explain-out").textContent = r.text;
        $("#explain-how").textContent = "Written by: " + r.method;
      } catch (err) { $("#explain-out").textContent = err.message; }
      btn.disabled = false;
    };
  } else if (S.tab === "elig") {
    P.innerHTML = d.groups.map(g => (g.logic === "OR" ? `<p class="hint">Any one of these is enough:</p>` : "") + g.criteria.map(c => `
      <div class="rule">
        <div class="rule-head"><span class="what">${esc(c.rule)}</span><span class="badge ${c.status}">${t(c.status)} · ${pct(c.p_met)}</span></div>
        <div class="official">${t("official")}: “${esc(c.rule_source.sentence)}”</div>
        ${c.votes.length ? `<ul class="votes">${c.votes.map(v => `<li><span>${esc(srcLabel(v))} ${t("says")} <b>${fmtVal(c.attribute, v.value)}</b></span>
          <span class="${v.says_met ? "yes" : "no"}">${v.says_met ? t("yes") : t("no")}</span><span class="hint">${t("weight")} ${v.weight.toFixed(2)}</span></li>`).join("")}</ul>`
          : `<p class="hint">${t("missing")}</p>`}
      </div>`).join("")).join("") || `<p class="hint">No rule in the official text could be checked automatically.</p>`;
  } else if (S.tab === "evidence") {
    P.innerHTML = `<h3 class="cardtitle" style="margin-top:0">${icon("graph")}${t("graph")}</h3>${graph(d)}
      <h3>${t("key_ev")}</h3>${d.facts_used.map(f => `<div class="fact"><div class="attr">${esc(attrLabel(f.attribute))}</div>
        <div class="val">${fmtVal(f.attribute, f.value)}</div><div class="quote">“${markQuote(f)}”<span class="src">${esc(docLabel(f))} · ${esc(f.document)}, ${esc(f.location)}${f.issued ? " · " + esc(f.issued) : ""}${isStale(f) ? ` <span class="tag stale">${t("stale")}</span>` : ""}</span></div></div>`).join("")}`;
  } else if (S.tab === "conflicts") {
    P.innerHTML = `<h3 class="cardtitle" style="margin-top:0">${icon("alert")}${t("conflicts_h")}</h3>
      ${d.conflicts.length ? d.conflicts.map(c => `<div class="note"><b>${t("disagree")}</b>${esc(c.summary)}</div>`).join("") : `<div class="note ok">${t("no_conflicts")}</div>`}
      ${d.reasons.length ? `<h3>${t("next_steps")}</h3>${d.reasons.map(r => `<div class="note warn">${esc(r)}</div>`).join("")}` : ""}
      ${d.manual_checks.length ? `<h3>${t("manual")} (${d.manual_checks.length})</h3><ul>${d.manual_checks.map(m => `<li>${esc(m)}</li>`).join("")}</ul>` : ""}`;
  } else if (S.tab === "audit") {
    const rec = d._record;
    P.innerHTML = `${rec ? `<div class="note ok"><b>${t("recorded_h")} #${rec.seq}</b><span class="hash">${esc(rec.hash)}</span></div>` : `<div class="note warn">${t("not_recorded")}</div>`}
      <details><summary>${t("trace")}</summary><pre class="hash" style="white-space:pre-wrap;max-height:26rem;overflow:auto">${esc(JSON.stringify(d, null, 2))}</pre></details>`;
  } else if (S.tab === "whatif") {
    P.innerHTML = `<p>${t("whatif_text")}</p><button type="button" class="btn primary" id="wi-open">${icon("sliders")}${t("whatif_go")}</button>`;
    $("#wi-open").onclick = async () => { S.whatIfScheme = d.scheme.id; await showPage("trust"); $("#p4")?.scrollIntoView({ block: "start" }); };
  }
}

function renderRail(d) {
  const rec = d._record;
  const ts = d.timestamp.replace("T", " ").slice(0, 16);
  const app = (d.scheme.application || "").replace(/\s+/g, " ").trim();
  $("#dec-rail").innerHTML = `
    <div class="card"><h2 class="cardtitle">${icon("bank")}${t("scheme_details")}</h2>
      <p><b>${t("benefits")}</b><br><span class="hint">${esc((d.scheme.benefits || "").slice(0, 320))}${(d.scheme.benefits || "").length > 320 ? "…" : ""}</span></p>
      ${app.replace(/Online|Offline|[:\-\s]/g, "").length > 10 ? `<details><summary>${t("how_apply")}</summary><p class="apptext">${esc(d.scheme.application)}</p></details>` : ""}
    </div>
    <div class="card"><h2 class="cardtitle">${icon("clock")}${t("timeline")}</h2>
      <ul class="timeline">
        <li><time>${esc(ts)} UTC</time>${t("tl_facts")} (${d.facts_used.length})</li>
        <li><time>${esc(ts)} UTC</time>${t("tl_rules")} (${d.groups.reduce((n, g) => n + g.criteria.length, 0)})</li>
        <li><time>${esc(ts)} UTC</time>${t("tl_decision")}: <span class="badge ${d.decision.split(" ")[0]}">${t(d.decision)}</span></li>
        <li class="${rec ? "" : "pending"}">${rec ? t("tl_recorded", { seq: rec.seq }) : t("tl_not_recorded")}</li>
      </ul></div>
    <div class="card"><h2 class="cardtitle">${icon("cpu")}${t("method")}</h2>
      <dl class="kv">
        <dt>${t("m_engine")}</dt><dd>${t("m_engine_v")}</dd><dt>${t("m_rules")}</dt><dd>${t("m_rules_v")}</dd>
        <dt>${t("m_trust")}</dt><dd>${t("m_trust_v")}</dd><dt>${t("m_explain")}</dt><dd>${t("m_explain_v")}</dd>
        <dt>${t("m_audit")}</dt><dd>${t("m_audit_v")}</dd><dt>${t("m_data")}</dt><dd>${t("m_data_v")}</dd>
      </dl></div>`;
}

$("#issue-btn").onclick = async e => {
  const btn = e.currentTarget; btn.disabled = true;
  try {
    const r = await post("/api/issue", { scheme_id: S.current.scheme.id, facts: S.facts, case_id: S.persona });
    const d = r.decision;
    S.apps.unshift({ decision_id: d.decision_id, scheme_id: d.scheme.id, name: d.scheme.name, decision: d.decision, p: d.p_eligible,
                     date: d.timestamp, reasons: d.reasons, application: d.scheme.application || "", manual: d.manual_checks || [], seq: r.seq, hash: r.hash });
    save(); updateBadges();
    S.current = d; S.current._record = { seq: r.seq, hash: r.hash };
    renderDecision(S.current, true);
  } catch (err) { btn.disabled = false; alertNote(err.message); }
};
function alertNote(msg) { $("#dec-main").insertAdjacentHTML("afterbegin", `<div class="note">${esc(msg)}</div>`); }

/* evidence map: sources → facts → rules → decision */
function graph(d) {
  const cols = [[], [], [], []], seen = new Set(), edges = [];
  const add = (c, id, label, color) => { if (!seen.has(id)) { seen.add(id); cols[c].push({ id, label, color }); } };
  const stColor = { met: "#1E7A4F", not_met: "#B3261E", conflict: "#B97C06", missing: "#8A90A2" };
  add(3, "DEC", t(d.decision), { ELIGIBLE: "#1E7A4F", "NEEDS REVIEW": "#B97C06", "NOT ELIGIBLE": "#B3261E" }[d.decision]);
  d.groups.forEach((g, gi) => g.criteria.forEach((c, ci) => {
    const rid = `R${gi}_${ci}`;
    add(2, rid, c.rule, stColor[c.status]);
    edges.push([rid, "DEC", c.p_met >= .5, 2]);
    c.votes.forEach(v => {
      add(1, v.fact_id, (c.attribute === "annual_income" ? inr(v.value) : String(v.value)), "#7FA7D9");
      add(0, "S" + v.source_key, srcLabel(v), "#233D8C");
      edges.push(["S" + v.source_key, v.fact_id, true, 1]);
      edges.push([v.fact_id, rid, v.says_met, 1 + 5 * v.weight]);
    });
  }));
  const rows = Math.max(...cols.map(c => c.length), 1), H = rows * 46 + 40, X = [105, 265, 480, 655], pos = {};
  cols.forEach((c, ci) => c.forEach((n, i) => pos[n.id] = [X[ci], 30 + (H - 40) * (i + .5) / c.length]));
  const short = s => s.length > 26 ? s.slice(0, 25) + "…" : s;
  const lines = edges.map(([a, b, ok, w]) => `<line x1="${pos[a][0]}" y1="${pos[a][1]}" x2="${pos[b][0]}" y2="${pos[b][1]}" stroke="${ok ? "#1E7A4F" : "#B3261E"}" stroke-opacity=".55" stroke-width="${w}"/>`).join("");
  const nodes = cols.flatMap(c => c.map(n => `<g><circle cx="${pos[n.id][0]}" cy="${pos[n.id][1]}" r="8" fill="${n.color}" stroke="none"/>
     <text x="${pos[n.id][0]}" y="${pos[n.id][1] - 13}" text-anchor="middle" font-size="12" fill="#151A2D" stroke="none">${esc(short(n.label))}</text></g>`)).join("");
  const heads = ["Sources", "Facts", "Rules", "Decision"].map((h, i) => `<text x="${X[i]}" y="14" text-anchor="middle" font-size="12" font-weight="700" fill="#4F566B" stroke="none">${h}</text>`).join("");
  return `<svg class="graph" viewBox="0 0 740 ${H}" role="img" aria-label="Evidence map from documents to the decision">${heads}${lines}${nodes}</svg>`;
}

/* ========== applications */
const STATUS = { recorded: "st_recorded", approved: "st_approved", rejected: "st_rejected", not_found: "st_not_found" };
async function renderApps() {
  if (!S.apps.length) { $("#apps-list").innerHTML = `<div class="card"><p class="hint">${t("no_apps")}</p></div>`; return; }
  let st = {};
  try { st = await post("/api/applications", { ids: S.apps.map(a => a.decision_id) }); } catch { /* offline: show saved info */ }
  $("#apps-list").innerHTML = S.apps.map((a, i) => {
    const s = (st[a.decision_id] || {}).status || "recorded";
    const steps = (a.reasons.length ? `<ul>${a.reasons.map(r => `<li>${esc(r)}</li>`).join("")}</ul>` : `<p>${t("no_blockers")}</p>`) +
      ((a.manual || []).length ? `<h4>${t("official_checks")}</h4><ul>${a.manual.map(m => `<li>${esc(m)}</li>`).join("")}</ul>` : "");
    return `<article class="card app ${s}">
      <div class="app-head"><h2>${esc(a.name)}</h2><span class="badge ${s}">${t(STATUS[s])}</span></div>
      <p class="hint">${t("applied_on")} ${esc(a.date.slice(0, 10))} · ${t(a.decision)} (${pct(a.p)}) · ${t("record")} #${a.seq}</p>
      <details open><summary>${t("next_steps")}</summary>${steps}
        ${a.application && a.application.replace(/[\s:\-]|Online|Offline/g, "").length > 10 ? `<h4>${t("how_apply")}</h4><p class="apptext">${esc(a.application)}</p>` : ""}</details>
      <div class="actions left" style="margin:1rem 0 0"><button type="button" class="btn ghost" data-open="${a.scheme_id}">${t("view_decision")}</button>
        <button type="button" class="btn ghost" data-remove="${i}">${t("remove")}</button></div>
    </article>`;
  }).join("");
  $$("[data-remove]").forEach(b => b.onclick = () => { S.apps.splice(+b.dataset.remove, 1); save(); updateBadges(); renderApps(); });
  $$("#apps-list [data-open]").forEach(b => b.onclick = () => openScheme(+b.dataset.open));
}

/* =============== trust page */
async function renderTrust() {
  const rows = S.profileRows || [];
  const cnt = st => rows.filter(r => r.status === st).length;
  const docs = new Set(S.facts.filter(f => f.source_type !== "self_declared").map(f => f.document));
  const example = S.facts.find(f => f.stale) || S.facts.find(f => f.source_type !== "self_declared");
  $("#p1").innerHTML = `
    <p>${t("p1_text", { f: S.facts.length, d: docs.size })}</p>
    <div class="tally">
      <span class="badge verified">${icon("check")} ${cnt("verified")} ${t("st_verified")}</span>
      <span class="badge conflict">${icon("alert")} ${cnt("conflict")} ${t("st_conflict")}</span>
      <span class="badge old_document">${icon("clock")} ${cnt("old_document")} ${t("st_old_document")}</span>
      <span class="badge self_declared">${icon("user")} ${cnt("self_declared")} ${t("st_self_declared")}</span></div>
    ${example ? `<div class="receipt-card"><span class="hint">${t("example_receipt")}</span>
      <div class="quote">“${markQuote(example)}”</div>
      <span class="src">${esc(example.source_label)} · ${esc(example.document)}, ${esc(example.location)}${example.issued ? " · " + esc(example.issued) : ""}${example.stale ? ` <span class="tag stale">${t("stale")}</span>` : ""}</span></div>` : ""}
    <p class="hint">${t("p1_rule")}</p>`;

  const ds = S.results.decisions;
  const bins = Array(10).fill(0);
  ds.forEach(d => bins[Math.min(9, Math.floor(d.p * 10))]++);
  const max = Math.max(...bins, 1), W = 520, H = 170;
  const bars = bins.map((b, i) => {
    const h = (H - 40) * b / max, x = 30 + i * 47, col = i < 3 ? "#B3261E" : i >= 7 ? "#1E7A4F" : "#B97C06";
    return `<rect x="${x}" y="${H - 25 - h}" width="40" height="${h}" fill="${col}" opacity=".85" stroke="none"/>
      <text x="${x + 20}" y="${H - 29 - h}" font-size="11" text-anchor="middle" fill="#151A2D" stroke="none">${b || ""}</text>
      <text x="${x + 20}" y="${H - 10}" font-size="10" text-anchor="middle" fill="#4F566B" stroke="none">${i * 10}%</text>`;
  }).join("");
  const rv = ds.filter(d => d.decision === "NEEDS REVIEW");
  const why = [["why_conflict", rv.filter(d => d.conflict).length], ["why_missing", rv.filter(d => d.missing.length).length],
               ["why_self", rv.filter(d => d.unverified.length).length], ["why_coverage", rv.filter(d => d.coverage < .5).length]];
  $("#p2").innerHTML = `
    <p>${t("p2_text", { n: ds.length.toLocaleString("en-IN") })}</p>
    <svg viewBox="0 0 ${W} ${H}" class="hist" role="img" aria-label="${t("p2_chart")}">${bars}</svg>
    <p class="hint">${t("p2_chart")}</p>
    <p>${t("p2_review", { n: rv.length })}</p>
    <ul class="whylist">${why.map(([k, n]) => `<li><b>${n}</b> ${t(k)}</li>`).join("")}</ul>`;

  let ver = { ok: true, message: "" }, n = 0;
  try { [ver, n] = await Promise.all([api("/api/verify"), api("/api/ledger").then(r => r.length)]); } catch { /* shown below */ }
  $("#p3").innerHTML = `
    <p>${t("p3_text")}</p>
    <div class="note ${ver.ok ? "ok" : ""}"><b>${ver.ok ? t("chain_ok", { n }) : t("chain_bad")}</b>${esc(ver.message)}</div>
    ${n ? `<button type="button" class="btn ghost" id="p3-tamper">${t("tamper")}</button>` : `<p class="hint">${t("p3_empty")}</p>`}
    <div id="p3-out" aria-live="polite"></div>`;
  if (n) $("#p3-tamper").onclick = async () => {
    const r = await post("/api/tamper-test", {});
    $("#p3-out").innerHTML = `<div class="note"><b>${t("tamper_caught")}</b>${t("tamper_detail", { seq: r.edited_record, from: esc(r.changed_from), to: esc(r.changed_to) })}</div>`;
  };

  let cands = [...ds.filter(d => d.conflict && d.decision !== "NOT ELIGIBLE"), ...ds.filter(d => !d.conflict && d.decision !== "NOT ELIGIBLE")].slice(0, 15);
  if (S.whatIfScheme != null && !cands.some(c => c.scheme_id === S.whatIfScheme)) {
    const extra = ds.find(d => d.scheme_id === S.whatIfScheme);
    if (extra) cands = [extra, ...cands];
  }
  let lab = null;
  try { lab = await post("/api/lab", { rounds: 10, per_round: 200, seed: 7 }); } catch { /* optional */ }
  $("#p4").innerHTML = `
    <p>${t("p4_text")}</p>
    ${cands.length ? `<div class="grid2">
      <label class="wide">${t("wi_scheme")}<select id="wi-scheme">${cands.map(d => `<option value="${d.scheme_id}">${d.conflict ? "⚠ " : ""}${esc(d.name)} (${pct(d.p)})</option>`).join("")}</select></label>
      <label>${t("wi_attr")}<select id="wi-attr"></select></label>
      <label>${t("wi_value")}<select id="wi-val"></select></label>
      <label id="wi-other-l" hidden>${t("wi_other")}<input id="wi-other" type="number"></label>
      <label>${t("wi_repeat")}<select id="wi-rep"><option value="1">1</option><option value="10">10</option><option value="50" selected>50</option></select></label></div>
      <div class="actions left" style="margin-top:1rem"><button type="button" class="btn primary" id="wi-run">${t("wi_run")}</button></div>
      <div id="wi-out" aria-live="polite"></div>` : `<p class="hint">${t("none")}</p>`}
    ${lab ? `<div class="note ok"><b>${t("lab_line_h")}</b>${t("lab_line", {
      a: (lab.summary["with learning"].false_approvals * 100).toFixed(1), b: (lab.summary["no learning"].false_approvals * 100).toFixed(1),
      s: lab.schemes, o: (lab.trust_history["income_certificate|stale"].slice(-1)[0]).toFixed(2) })}</div>` : ""}`;
  if (!cands.length) return;
  if (S.whatIfScheme != null) $("#wi-scheme").value = String(S.whatIfScheme);
  const fillAttrs = async () => {
    const d = await post("/api/decision", { scheme_id: +$("#wi-scheme").value, facts: S.facts });
    const attrs = [...new Set(d.groups.flatMap(g => g.criteria.map(c => c.attribute)))].filter(a => a !== "state")
      .sort((a, b) => (d.conflicts.some(c => c.attribute === b) ? 1 : 0) - (d.conflicts.some(c => c.attribute === a) ? 1 : 0));
    $("#wi-attr").innerHTML = attrs.map(a => `<option value="${a}">${esc(S.meta.attributes[a] || a)}</option>`).join("") || `<option value="">—</option>`;
    fillVals();
  };
  const fillVals = () => {
    const a = $("#wi-attr").value;
    const vals = [...new Map(S.facts.filter(f => f.attribute === a).map(f => [JSON.stringify(f.value), f])).values()];
    $("#wi-val").innerHTML = vals.map(f => `<option value='${esc(JSON.stringify(f.value))}'>${fmtVal(a, f.value)} — ${t("as_in")} ${esc(f.source_label)}${f.stale ? " (" + t("stale") + ")" : ""}</option>`).join("") +
      (["annual_income", "age", "disability"].includes(a) ? `<option value="__other">${t("wi_other")}</option>` : "");
    $("#wi-other-l").hidden = $("#wi-val").value !== "__other";
  };
  $("#wi-scheme").onchange = fillAttrs;
  $("#wi-attr").onchange = fillVals;
  $("#wi-val").onchange = () => $("#wi-other-l").hidden = $("#wi-val").value !== "__other";
  $("#wi-run").onclick = async e => {
    const btn = e.currentTarget;
    const a = $("#wi-attr").value;
    if (!a) return;
    const raw = $("#wi-val").value;
    const value = raw === "__other" ? $("#wi-other").value : JSON.parse(raw);
    if (value === "" || value == null) { $("#wi-out").innerHTML = `<div class="note warn">${t("wi_need_value")}</div>`; return; }
    btn.disabled = true;
    try {
      const r = await post("/api/what-if", { scheme_id: +$("#wi-scheme").value, facts: S.facts, verified: { [a]: value }, repeats: +$("#wi-rep").value });
      const rep = r.report;
      const rowsA = rep.attribution.map(x => `<tr><td>${esc(x.source_label)}</td><td>${fmtVal(x.attribute, x.claimed)}</td>
        <td class="verdict-${esc(x.verdict.split(" ")[0])}">${x.verdict === "MISLEADING" ? t("misleading") : x.verdict === "correct" ? t("correct") : esc(x.verdict)}</td></tr>`).join("");
      const rowsT = Object.entries(rep.trust_updates).map(([k, v]) => `<tr><td>${esc((S.meta.doc_types[k.split("|")[0]] || k) + (k.includes("stale") ? " (" + t("stale") + ")" : ""))}</td>
        <td><span class="tbar"><span style="width:${pct(v.before)}"></span></span> ${v.before.toFixed(2)}</td>
        <td><span class="tbar ${v.after < v.before ? "down" : "up"}"><span style="width:${pct(v.after)}"></span></span> <b>${v.after.toFixed(2)}</b></td></tr>`).join("");
      $("#wi-out").innerHTML = `
        <ol class="story">
          <li>${t("story1", { dep: t(r.department_decision === "approved" ? "dep_approved" : "dep_rejected"), pred: t(r.before.decision), p: pct(r.before.p) })}
            <b>${rep.prediction_correct ? t("story_right") : t("story_wrong")}</b></li>
          <li>${t("story2")}<table><thead><tr><th>${t("source")}</th><th>${t("claimed")}</th><th>${t("verdict")}</th></tr></thead><tbody>${rowsA}</tbody></table></li>
          <li>${t(r.repeats > 1 ? "story3n" : "story3", { n: r.repeats })}<table><thead><tr><th>${t("source")}</th><th>${t("before")}</th><th>${t("after")}</th></tr></thead><tbody>${rowsT}</tbody></table></li>
          <li>${t("story4", { b: t(r.before.decision), bp: pct(r.before.p), a: t(r.after.decision), ap: pct(r.after.p) })}</li>
        </ol>
        <p class="hint">${t("sandbox_note")}</p>`;
    } catch (err) { $("#wi-out").innerHTML = `<div class="note">${esc(err.message)}</div>`; }
    btn.disabled = false;
  };
  await fillAttrs();
}

/* ============ officer: audit trail */
async function loadChain(broken) {
  const recs = await api("/api/ledger");
  $("#chain").innerHTML = recs.length ? recs.slice().reverse().map(r => `
    <li class="${r.type}${broken === r.seq ? " broken" : ""}">
      <div class="row"><span class="seq">#${r.seq} · ${esc(r.type)}</span><span class="hint">${esc(r.ts.replace("T", " "))} UTC</span></div>
      <div><b>${esc(r.subject)}</b> — ${esc(r.summary)}</div>
      <div class="hash">hash ${esc(r.hash.slice(0, 32))}…<br>previous ${esc(r.prev_hash.slice(0, 32))}…</div>
    </li>`).join("") : `<li>No records yet. Apply to a scheme from the citizen side, then come back.</li>`;
  try {
    const full = await api("/api/ledger-export");
    $("#download-ledger").href = URL.createObjectURL(new Blob([JSON.stringify(full, null, 2)], { type: "application/json" }));
  } catch { /* empty ledger */ }
}
$("#verify-btn").onclick = async () => {
  const r = await api("/api/verify");
  $("#verify-msg").innerHTML = `<div class="note ${r.ok ? "ok" : ""}"><b>${r.ok ? "The record is intact" : "The record was changed"}</b>${esc(r.message)}</div>`;
  loadChain(r.first_bad);
};
$("#tamper-btn").onclick = async () => {
  try {
    const r = await post("/api/tamper-test", {});
    $("#verify-msg").innerHTML = `<div class="note"><b>${t("tamper_caught")}</b>${t("tamper_detail", { seq: r.edited_record, from: esc(r.changed_from), to: esc(r.changed_to) })}</div>`;
    loadChain(r.edited_record);
  } catch (e) { $("#verify-msg").innerHTML = `<div class="note warn">${esc(e.message)}</div>`; }
};

/* ======= officer: close a case */
async function loadClose() {
  const open = await api("/api/open-decisions");
  if (!open.length) { $("#close-form").innerHTML = `<p class="hint">No open decisions. Apply to a scheme from the citizen side first.</p>`; return; }
  $("#close-form").innerHTML = `
    <label class="wide">Decision<select id="c-dec">${open.map((o, i) => `<option value="${i}">${esc(o.scheme)} — ${t(o.decision)} (${pct(o.p)})</option>`).join("")}</select></label>
    <fieldset style="border:0;padding:0;margin:1rem 0"><legend><b>What did the department decide?</b></legend>
      <label class="check"><input type="radio" name="c-out" value="approved"> Approved</label>
      <label class="check"><input type="radio" name="c-out" value="rejected" checked> Rejected</label></fieldset>
    <p><b>Values the official verified</b> <span class="hint">(optional, leave blank if unknown)</span></p>
    <div class="grid2" id="c-ver"></div>
    <div class="actions left" style="margin-top:1rem"><button type="button" class="btn primary" id="c-go">Record outcome and find the cause</button></div>`;
  const draw = () => {
    const o = open[+$("#c-dec").value];
    $("#c-ver").innerHTML = o.attributes.map(a => `<label>${esc(a.label)}<input data-attr="${a.key}" type="${["annual_income", "age", "disability"].includes(a.key) ? "number" : "text"}"></label>`).join("");
  };
  $("#c-dec").onchange = draw; draw();
  $("#c-go").onclick = async e => {
    const btn = e.currentTarget;
    const o = open[+$("#c-dec").value];
    const verified = {};
    $$("#c-ver input").forEach(i => { if (i.value !== "") verified[i.dataset.attr] = i.value; });
    btn.disabled = true;
    try {
      const r = await post("/api/outcome", { decision_id: o.decision_id, approved: $('input[name="c-out"]:checked').value === "approved", verified });
      renderReport(r); loadClose();
    } catch (err) { $("#close-report").innerHTML = `<div class="note">${esc(err.message)}</div>`; btn.disabled = false; }
  };
}
function renderReport({ report: r, redecided }) {
  const keyLabel = k => (S.meta?.doc_types?.[k.split("|")[0]] || k) + (k.includes("stale") ? " (3+ years old)" : "");
  const rows = r.attribution.map(a => `<tr><td>${esc(a.source_label)}</td><td>${esc(S.meta?.attributes?.[a.attribute] || a.attribute)}</td><td>${a.attribute === "annual_income" ? inr(a.claimed) : esc(a.claimed)}</td>
    <td>${a.verified == null ? "—" : (a.attribute === "annual_income" ? inr(a.verified) : esc(a.verified))}</td>
    <td class="verdict-${esc(a.verdict.split(" ")[0])}">${esc(a.verdict)}</td><td>${a.impact == null ? "—" : a.impact.toFixed(3)}</td></tr>`).join("");
  const tu = Object.entries(r.trust_updates).map(([k, v]) => `<tr><td>${esc(keyLabel(k))}</td><td>${v.before.toFixed(3)}</td><td><b>${v.after.toFixed(3)}</b></td></tr>`).join("");
  $("#close-report").innerHTML = `<div class="card">
    <div class="note ${r.prediction_correct ? "ok" : ""}"><b>${r.prediction_correct ? "Prediction was right" : "Prediction was wrong"}</b>
      Predicted ${esc(r.predicted)} (${pct(r.predicted_p_eligible)}), the department ${esc(r.actual)} it. Brier score ${r.brier.toFixed(3)}. Cause found by ${esc(r.method)}.</div>
    <h3>Which evidence was responsible</h3>
    <table><thead><tr><th>Source</th><th>About</th><th>Claimed</th><th>Verified</th><th>Verdict</th><th>Impact</th></tr></thead><tbody>${rows}</tbody></table>
    ${r.method.startsWith("counterfactual") ? `<p class="hint">Impact: how much closer to the real outcome the decision would have been without this fact. Positive means the fact misled the decision.</p>` : ""}
    ${r.wrong_criteria.map(w => `<div class="note">Rule judged wrongly: <strong>${esc(w.rule)}</strong>. The engine gave ${pct(w.engine_p_met)}, the truth was ${w.truth ? "met" : "not met"}.</div>`).join("")}
    <h3>Trust updates for future decisions</h3>
    ${tu ? `<table><thead><tr><th>Source</th><th>Before</th><th>After</th></tr></thead><tbody>${tu}</tbody></table>` : `<p class="hint">The prediction was right and nothing was verified, so trust is unchanged.</p>`}
    <p>Same case decided again with the new trust: <b>${t(redecided.decision)}</b>, ${pct(redecided.p)}.</p></div>`;
}

/* =============== officer: learning test */
async function runLab() {
  const btn = $("#lab-btn"); btn.disabled = true;
  $("#lab-out").innerHTML = `<p class="hint">${t("loading")}</p>`;
  try {
    const r = await post("/api/lab", { rounds: +$("#lab-rounds").value, per_round: +$("#lab-per").value, seed: 7 });
    const L = r.summary["with learning"], N = r.summary["no learning"];
    const arm = a => r.rounds.filter(x => x.arm === a);
    const k = (ic, cls, big, label, sub) => `<div class="kpi"><span class="ic ${cls}">${icon(ic)}</span><div><p>${label}</p><div class="big">${big}</div><p>${sub}</p></div></div>`;
    $("#lab-out").innerHTML = `
      <div class="kpis">
        ${k("x", "r", (L.false_approvals * 100).toFixed(1) + "%", "Wrong approvals", `vs ${(N.false_approvals * 100).toFixed(1)}% without learning`)}
        ${k("check", "g", (L.accuracy * 100).toFixed(1) + "%", "Accuracy", `vs ${(N.accuracy * 100).toFixed(1)}% without learning`)}
        ${k("chart", "", L.brier.toFixed(3), "Calibration (Brier, lower is better)", `vs ${N.brier.toFixed(3)}`)}
      </div>
      <p class="hint">Averages over the second half of the rounds, on ${r.schemes} real schemes.</p>
      <div class="charts">
        <div class="chart"><h3>Wrong approvals per round</h3>${lineChart([
          { name: "with learning", color: "#1E7A4F", ys: arm("with learning").map(x => x.false_approvals) },
          { name: "no learning", color: "#8A90A2", ys: arm("no learning").map(x => x.false_approvals) }], true)}</div>
        <div class="chart"><h3>How much each source is trusted</h3>${lineChart([
          { name: "income certificate, 3 years old", color: "#B3261E", ys: r.trust_history["income_certificate|stale"] },
          { name: "self-declared", color: "#B97C06", ys: r.trust_history.self_declared },
          { name: "bank statement", color: "#233D8C", ys: r.trust_history.bank_statement },
          { name: "recent income certificate", color: "#1E7A4F", ys: r.trust_history.income_certificate }], false, [0, 1])}</div>
      </div>
      <p>Nobody told the system that old certificates are unreliable. It found out from the outcomes.</p>`;
  } catch (e) { $("#lab-out").innerHTML = `<div class="note">${esc(e.message)}</div>`; }
  btn.disabled = false;
}
$("#lab-btn").onclick = runLab;
function lineChart(series, asPct, range) {
  const W = 460, H = 240, P = { l: 46, r: 12, t: 12, b: 30 };
  const all = series.flatMap(s => s.ys);
  const [lo, hi] = range || [0, Math.max(...all) * 1.15];
  const n = Math.max(...series.map(s => s.ys.length));
  const x = i => P.l + (W - P.l - P.r) * (n > 1 ? i / (n - 1) : 0);
  const y = v => H - P.b - (H - P.t - P.b) * (v - lo) / ((hi - lo) || 1);
  const ticks = [0, .25, .5, .75, 1].map(f => lo + f * (hi - lo));
  const grid = ticks.map(v => `<line x1="${P.l}" x2="${W - P.r}" y1="${y(v)}" y2="${y(v)}" stroke="#E3E7EF" stroke-width="1"/><text x="${P.l - 6}" y="${y(v) + 4}" text-anchor="end" font-size="11" fill="#4F566B" stroke="none">${asPct ? (Math.round(v * 1000) / 10) + "%" : v.toFixed(2)}</text>`).join("");
  const lines = series.map(s => `<polyline fill="none" stroke="${s.color}" stroke-width="3" points="${s.ys.map((v, i) => `${x(i)},${y(v)}`).join(" ")}"/>`).join("");
  const xl = `<text x="${W / 2}" y="${H - 6}" text-anchor="middle" font-size="11" fill="#4F566B" stroke="none">round</text>`;
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${series.map(s => s.name).join(", ")}">${grid}${lines}${xl}</svg>
    <div class="legend">${series.map(s => `<span><i style="background:${s.color}"></i>${esc(s.name)}</span>`).join("")}</div>`;
}

/* ========== officer: scheme rules */
let qTimer;
$("#scheme-q").oninput = e => { clearTimeout(qTimer); qTimer = setTimeout(() => searchSchemes(e.target.value), 250); };
async function searchSchemes(q) {
  const hits = await api("/api/schemes?q=" + encodeURIComponent(q));
  $("#scheme-hits").innerHTML = hits.map(h => `<li><button type="button" data-id="${h.id}">${esc(h.name)} <span class="hint">· ${esc(h.level)}</span></button></li>`).join("")
    || (q.length > 1 ? `<li class="hint">${t("none")}</li>` : "");
  $$("#scheme-hits button").forEach(b => b.onclick = () => showScheme(+b.dataset.id));
}
async function showScheme(id) {
  const s = await api("/api/scheme/" + id);
  $("#scheme-detail").innerHTML = `<div class="card"><h2>${esc(s.name)}</h2>
    ${s.for_organisations ? `<div class="note warn">This scheme is for organisations, so it is not shown to citizens.</div>` : ""}
    <div class="two">
      <div><h3>Official eligibility text</h3><p style="white-space:pre-wrap">${esc(s.eligibility_text)}</p></div>
      <div><h3>Rules TrustChain can check</h3>
        ${s.rules.map(g => `<div class="rule">${g.length > 1 ? `<p class="hint">Any one of:</p>` : ""}${g.map(r => `<div><b>${esc(r.rule)}</b></div><div class="official">“${esc(r.sentence)}”</div>`).join("")}</div>`).join("") || "<p>None</p>"}
        ${s.manual_checks.length ? `<h3>Needs a person to check</h3><ul>${s.manual_checks.map(m => `<li>${esc(m)}</li>`).join("")}</ul>` : ""}
      </div></div></div>`;
}

/* ======== case agent */
const ASK_CHIPS = ["ask_s1", "ask_s2", "ask_s3"];
function renderAsk() {
  [["#ask-chips", "#ask-q"], ["#askd-chips", "#askd-q"]].forEach(([box, input]) => {
    $(box).innerHTML = ASK_CHIPS.map(k => `<button type="button" class="chipbtn">${esc(t(k))}</button>`).join("");
    $$(box + " .chipbtn").forEach(b => b.onclick = () => { $(input).value = b.textContent; $(input).focus(); });
  });
}
function renderAgent(r) {
  const toolName = n => t("tool_" + n);
  const answer = r.answer.map(a => `<li>${esc(a.text)} ${a.cites.map(c => `<a class="cite" href="#step-${r.seq}-${c}">${esc(c)}</a>`).join("")}</li>`).join("");
  const removed = r.removed.length ? `<details class="removed"><summary>${t("ask_removed")} (${r.removed.length})</summary><ul>${
    r.removed.map(x => `<li><s>${esc(x.text)}</s><br><small>${esc(x.problems.join("; "))}</small></li>`).join("")}</ul></details>` : "";
  const steps = r.steps.map(s => `<li id="step-${r.seq}-${s.id}">
      <div class="row"><b>${esc(s.id)} · ${esc(toolName(s.tool))}</b><code>${esc(s.tool)}(${esc(JSON.stringify(s.args))})</code></div>
      ${s.thought ? `<div class="hint">${t("ask_thought")}: ${esc(s.thought)}</div>` : ""}
      <div>${esc(s.summary)}</div>
      <details><summary>${t("ask_raw")}</summary><pre>${esc(JSON.stringify(r.results[s.id], null, 2))}</pre></details>
      <div class="hash">sha256 ${esc(s.result_sha256.slice(0, 32))}…</div></li>`).join("");
  const ok = r.check.removed === 0;
  return `<article class="card agentcard">
    <p class="hint askq">“${esc(r.question)}”</p>
    ${r.mode.startsWith("fixed") ? `<div class="note warn">${t("ask_fallback")}${r.note ? `<br><small>${esc(r.note)}</small>` : ""}</div>` : ""}
    <ol class="ans">${answer}</ol>
    <div class="note ${ok ? "ok" : "warn"}"><b>${t("ask_check", { v: r.check.verified, c: r.check.claims })}</b>${r.check.repaired ? " " + t("ask_repaired") : ""}</div>
    ${removed}
    <details class="trace"><summary>${t("ask_trace", { n: r.steps.length })}</summary><ol>${steps}</ol></details>
    <p class="hint">${t("ask_record", { seq: r.seq })} · <span class="hash">${esc(r.hash.slice(0, 24))}…</span> · ${t("ask_calls", { n: r.usage.calls, s: r.usage.seconds })}${r.usage.providers.length ? " · " + esc([...new Set(r.usage.providers)].join(" → ")) : ""}</p>
  </article>`;
}
async function askAgent(input, out, btn, newestFirst) {
  const q = $(input).value.trim();
  if (q.length < 3) { $(input).focus(); return; }
  if (!S.facts.length) await refreshFacts();
  btn.disabled = true; const label = btn.querySelector("span"); const old = label.textContent; label.textContent = t("ask_busy");
  let html;
  try {
    const r = await post("/api/agent", { question: q, facts: S.facts, need: S.need, language: S.lang === "hi" ? "Hindi" : "English", case_id: S.persona });
    html = renderAgent(r);
    if (!newestFirst) $(input).value = "";
  } catch (err) { html = `<div class="note warn">${esc(err.message)}</div>`; }
  finally { btn.disabled = false; label.textContent = old; }
  $(out).insertAdjacentHTML(newestFirst ? "afterbegin" : "beforeend", html);
  $$(out + " .cite").forEach(a => a.onclick = ev => {
    const li = $(a.getAttribute("href")); if (!li) return;
    ev.preventDefault(); li.closest("details.trace").open = true; li.scrollIntoView({ behavior: reduceMotion() ? "auto" : "smooth", block: "center" });
    li.classList.add("flash"); setTimeout(() => li.classList.remove("flash"), 1500);
  });
  if (!newestFirst) { const body = $("#askd-body"); body.scrollTop = body.scrollHeight; }
}
$("#ask-btn").onclick = e => askAgent("#ask-q", "#ask-out", e.currentTarget, true);
$("#askd-btn").onclick = e => askAgent("#askd-q", "#askd-out", e.currentTarget, false);
[["#ask-q", "#ask-btn"], ["#askd-q", "#askd-btn"]].forEach(([q, b]) =>
  $(q).addEventListener("keydown", e => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) $(b).click(); }));

/* the same agent as a pop-up panel, on any page once there is a profile */
function updateAskFab() {
  const show = !!S.form && S.page !== "ask" && S.page !== "profile";
  $("#ask-fab").hidden = !show || !$("#ask-drawer").hidden;
  if (!show) { closeDrawer(); $("#ask-nudge").hidden = true; }
}
function openDrawer() {
  renderAsk();
  $("#ask-drawer").hidden = false; $("#ask-nudge").hidden = true; $("#ask-fab").hidden = true;
  $("#ask-fab").setAttribute("aria-expanded", "true");
  $("#askd-q").focus();
}
function closeDrawer() {
  if ($("#ask-drawer").hidden) return;
  $("#ask-drawer").hidden = true; $("#ask-fab").setAttribute("aria-expanded", "false");
  updateAskFab(); if (!$("#ask-fab").hidden) $("#ask-fab").focus();
}
let nudged = false;
function nudgeAsk() {
  if (nudged || !$("#ask-drawer").hidden) return;
  nudged = true; $("#ask-nudge").hidden = false;
  setTimeout(() => $("#ask-nudge").hidden = true, 12000);
}
$("#ask-fab").onclick = openDrawer;
$("#ask-nudge-open").onclick = openDrawer;
$("#ask-nudge-x").onclick = () => $("#ask-nudge").hidden = true;
$("#askd-close").onclick = closeDrawer;
document.addEventListener("keydown", e => { if (e.key === "Escape") closeDrawer(); });

/* ============ start */
(async function init() {
  fetch(API + "/api/health").catch(() => {});  // start waking the free-tier server immediately
  try {
    S.meta = await api("/api/meta");
    $("#state-select").innerHTML = S.meta.states.map(s => `<option>${esc(s)}</option>`).join("");
    $("#occ-select").innerHTML = S.meta.occupations.map(o => `<option value="${o}">${esc(o.replace(/_/g, " "))}</option>`).join("");
    const ps = await api("/api/personas");
    $("#persona-buttons").innerHTML = ps.map((p, i) => {
      const [who, rest] = p.name.split(" — ");
      return `<button type="button" class="persona" data-i="${i}"><b>${esc(who)}</b><small>${esc(rest)}</small></button>`;
    }).join("");
    $$(".persona").forEach(b => b.onclick = () => loadPersona(ps[+b.dataset.i], b));
    const saved = loadSaved();
    if (saved && saved.form) {
      Object.assign(S, { name: saved.name || "", photo: saved.photo || "", form: saved.form, need: saved.need || "", docs: saved.docs || {}, extra: saved.extra || [], apps: saved.apps || [] });
      writeForm(S.form, S.need); renderDocs(); updateIdentity(); updateBadges();
      await refreshFacts(); S.step = 3;
    } else {
      writeForm(DEFAULT_FORM, ""); renderDocs();
    }
    applyI18n();
    showPage("dashboard", { keepScroll: true });
  } catch (e) {
    $("#main").insertAdjacentHTML("afterbegin", `<div class="note"><b>Cannot reach the TrustChain server.</b>${esc(e.message)}. The free server may still be starting: wait a minute and refresh. If it keeps failing, check that frontend/config.js points to your Render URL.</div>`);
  }
})();
})();
