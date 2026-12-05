"""
Evidence layer: every fact about a citizen carries its PROVENANCE.

A Fact says not just "income = 1,80,000" but: which document, which line, the exact quote,
what kind of source it is, when that document was issued, how it was read, and how sure the
reader was. The decision engine weighs facts by how much each kind of source is trusted, and the
learning loop changes that trust when real outcomes show a source misled us.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, asdict, field
from datetime import date, datetime

from rules import STATE_ALIASES

# Which document can prove which attribute, and a human-readable name.
DOC_TYPES = {
    "self_declared":            {"label": "Self-declared (application form)", "attributes": "any"},
    "aadhaar":                  {"label": "Aadhaar card", "attributes": ["age", "gender", "state"]},
    "income_certificate":       {"label": "Income certificate", "attributes": ["annual_income", "state"]},
    "bank_statement":           {"label": "Bank statement (12 months)", "attributes": ["annual_income"]},
    "caste_certificate":        {"label": "Caste certificate", "attributes": ["caste"]},
    "ration_card":              {"label": "Ration card", "attributes": ["bpl", "state"]},
    "disability_certificate":   {"label": "Disability certificate (UDID)", "attributes": ["disability"]},
    "land_record":              {"label": "Land record (7/12, khatauni)", "attributes": ["occupation"]},
    "student_id":               {"label": "Student ID / bonafide certificate", "attributes": ["occupation"]},
    "spouse_death_certificate": {"label": "Spouse's death certificate", "attributes": ["marital"]},
}

ATTRIBUTES = {
    "age": "Age", "gender": "Gender", "annual_income": "Annual family income (₹)", "state": "State of residence",
    "caste": "Social category", "bpl": "Below Poverty Line", "disability": "Disability (%)",
    "occupation": "Occupation", "marital": "Marital status",
}

# Attributes whose truth changes over time: an old document about them is less reliable.
VOLATILE = {"annual_income", "bpl", "occupation"}
STALE_AFTER_MONTHS = 24

# What to ask the citizen for when an attribute is missing.
DOCS_FOR = {a: [k for k, v in DOC_TYPES.items() if v["attributes"] != "any" and a in v["attributes"]]
            for a in ATTRIBUTES}


@dataclass
class Fact:
    attribute: str
    value: object
    source_type: str              # key of DOC_TYPES
    document: str                 # file / form name
    location: str                 # where in the document ("line 7", "form field")
    quote: str                    # exact text the value was read from
    issued: str | None = None     # ISO date the document was issued
    method: str = "form"          # form | regex | pdf-text+regex | gemini-vision | groq-text
    extraction_confidence: float = 1.0
    fact_id: str = field(default="")

    def __post_init__(self):
        if not self.fact_id:
            raw = f"{self.attribute}|{self.value}|{self.source_type}|{self.document}|{self.location}"
            self.fact_id = "F-" + hashlib.sha1(raw.encode()).hexdigest()[:8]

    def is_stale(self, today: date | None = None) -> bool:
        if not self.issued or self.attribute not in VOLATILE:
            return False
        today = today or date.today()
        d = datetime.fromisoformat(self.issued).date()
        return (today.year - d.year) * 12 + (today.month - d.month) > STALE_AFTER_MONTHS

    def source_key(self, today: date | None = None) -> str:
        """The key under which trust is learned: source type, plus '|stale' for old documents about
        things that change. This lets the system LEARN that stale income certificates mislead."""
        return self.source_type + ("|stale" if self.is_stale(today) else "")

    def to_dict(self):
        d = asdict(self)
        d["source_key"] = self.source_key()
        return d


# ----------------------------------------------------------------------------- form → facts
def facts_from_form(form: dict, name="Application form") -> list[Fact]:
    facts = []
    for attr, val in form.items():
        if val in (None, "", [], "Not stated"):
            continue
        facts.append(Fact(attr, val, "self_declared", name, f"field '{ATTRIBUTES.get(attr, attr)}'",
                          f"{ATTRIBUTES.get(attr, attr)}: {val}", issued=date.today().isoformat(), method="form"))
    return facts


# ----------------------------------------------------------------------------- document text → facts
DATE_RX = r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})"


def _date(text):
    m = re.search(r"(?:date of issue|issued on|issue date|statement period.*?to|dated?)\s*[:\-]?\s*" + DATE_RX, text, re.I)
    if not m:
        return None
    d, mth, y = map(int, m.groups())
    try:
        return date(y, mth, d).isoformat()
    except ValueError:
        return None


def _rupees(s):
    s = s.replace(",", "")
    m = re.search(r"([\d.]+)\s*(lakh|lac)?", s, re.I)
    if not m:
        return None
    v = float(m.group(1))
    return v * 1e5 if m.group(2) else v


def detect_doc_type(text: str) -> str | None:
    t = text.lower()
    checks = [("income_certificate", r"income certificate"), ("bank_statement", r"statement of account|bank statement"),
              ("caste_certificate", r"caste certificate|community certificate|tribe certificate"),
              ("ration_card", r"ration card|public distribution"), ("disability_certificate", r"disability certificate|udid"),
              ("land_record", r"land record|khatauni|7/12|record of rights|survey no"),
              ("student_id", r"bonafide|student id|identity card.*(college|school|university)"),
              ("spouse_death_certificate", r"death certificate"), ("aadhaar", r"aadhaar|unique identification")]
    for k, rx in checks:
        if re.search(rx, t):
            return k
    return None


def _line_of(text, pos):
    return f"line {text[:pos].count(chr(10)) + 1}"


def _quote(text, m):
    a = text.rfind("\n", 0, m.start()) + 1
    b = text.find("\n", m.end())
    return text[a:b if b != -1 else None].strip()


def facts_from_text(text: str, document: str, doc_type: str | None = None, method="regex") -> list[Fact]:
    """Deterministic extractor for the text of a document (typed .txt or text-layer PDF)."""
    doc_type = doc_type or detect_doc_type(text)
    if doc_type is None:
        return []
    issued = _date(text)
    out = []

    def add(attr, val, m, conf=0.95):
        out.append(Fact(attr, val, doc_type, document, _line_of(text, m.start()), _quote(text, m), issued, method, conf))

    if doc_type == "income_certificate":
        m = re.search(r"income[^\n]*\n?[^\n]*?(?:rs\.?|₹|inr)\s*([\d,]+(?:\.\d+)?\s*(?:lakh|lac)?)", text, re.I)
        if m:
            add("annual_income", _rupees(m.group(1)), m)
    if doc_type == "bank_statement":
        m = re.search(r"total credits?[^\n]*?(?:rs\.?|₹|inr)?\s*([\d,]{4,}(?:\.\d+)?)", text, re.I)
        if m:
            add("annual_income", _rupees(m.group(1)), m, conf=0.85)  # credits ≈ income, a proxy
    if doc_type in ("aadhaar",):
        m = re.search(r"(?:dob|date of birth|year of birth)\s*[:\-]?\s*" + DATE_RX, text, re.I)
        if m:
            d, mth, y = map(int, m.groups()[-3:])
            today = date.today()
            age = today.year - y - ((today.month, today.day) < (mth, d))
            add("age", age, m, 0.98)
        m = re.search(r"\b(male|female|transgender)\b", text, re.I)
        if m:
            add("gender", m.group(1).lower(), m, 0.98)
    if doc_type in ("aadhaar", "income_certificate", "ration_card"):
        for k, v in STATE_ALIASES.items():
            m = re.search(r"\b" + re.escape(k) + r"\b", text, re.I)
            if m:
                add("state", v, m, 0.9)
                break
    if doc_type == "caste_certificate":
        m = re.search(r"\b(scheduled caste|scheduled tribe|other backward class|obc|sc|st|ews)\b", text, re.I)
        if m:
            g = m.group(1).lower()
            val = {"scheduled caste": "SC", "sc": "SC", "scheduled tribe": "ST", "st": "ST",
                   "other backward class": "OBC", "obc": "OBC", "ews": "EWS"}[g]
            add("caste", val, m)
    if doc_type == "ration_card":
        m = re.search(r"card type\s*[:\-]?\s*(bpl|aay|antyodaya|apl|phh|nphh)", text, re.I)
        if m:
            add("bpl", m.group(1).lower() in ("bpl", "aay", "antyodaya", "phh"), m)
    if doc_type == "disability_certificate":
        m = re.search(r"(\d{1,3})\s*%", text)
        if m:
            add("disability", int(m.group(1)), m)
    if doc_type == "land_record":
        m = re.search(r"(?:area|land)[^\n]*?([\d.]+)\s*(hectare|acre|ha)", text, re.I)
        if m:
            add("occupation", "farmer", m, 0.85)
    if doc_type == "student_id":
        m = re.search(r"(?:is a bonafide student|studying|enrolled)[^\n]*", text, re.I)
        if m:
            add("occupation", "student", m, 0.95)
    if doc_type == "spouse_death_certificate":
        m = re.search(r"(?:husband|spouse|wife)[^\n]*", text, re.I)
        if m:
            add("marital", "widow", m, 0.9)
    return out


def facts_from_pdf(data: bytes, document: str) -> tuple[list[Fact], str]:
    """Text-layer PDFs are read locally (no API). Returns facts and the extracted text."""
    from io import BytesIO
    from pypdf import PdfReader
    text = "\n".join((p.extract_text() or "") for p in PdfReader(BytesIO(data)).pages)
    return facts_from_text(text, document, method="pdf-text+regex"), text
