"""
Rule parser: turns each scheme's free-text eligibility into structured, checkable criteria.

Every criterion keeps its PROVENANCE: the exact sentence it came from. So when TrustChain says
"income must be <= Rs 2,50,000", it can also show the line of the official scheme text that says so.

Approach: transparent pattern matching (no black box), per sentence.
* A sentence can yield several criteria. If it joins them with "or", they form an OR-group.
* Requirement sentences we cannot turn into a check ("must have a bank account") are kept as
  'manual_check' conditions, shown to the user instead of being silently ignored.
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field, asdict

STATES = ['Andaman and Nicobar Islands', 'Andhra Pradesh', 'Arunachal Pradesh', 'Assam', 'Bihar', 'Chandigarh',
          'Chhattisgarh', 'Dadra & Nagar Haveli and Daman & Diu', 'Delhi', 'Goa', 'Gujarat', 'Haryana',
          'Himachal Pradesh', 'Jammu and Kashmir', 'Jharkhand', 'Karnataka', 'Kerala', 'Ladakh', 'Lakshadweep',
          'Madhya Pradesh', 'Maharashtra', 'Manipur', 'Meghalaya', 'Mizoram', 'Nagaland', 'Odisha', 'Puducherry',
          'Punjab', 'Rajasthan', 'Sikkim', 'Tamil Nadu', 'Telangana', 'Tripura', 'Uttar Pradesh', 'Uttarakhand',
          'West Bengal']
STATE_ALIASES = {s.lower(): s for s in STATES}
STATE_ALIASES.update({"orissa": "Odisha", "pondicherry": "Puducherry", "j&k": "Jammu and Kashmir",
                      "jammu & kashmir": "Jammu and Kashmir", "nct of delhi": "Delhi", "uttaranchal": "Uttarakhand"})

OCCUPATIONS = {
    "farmer": r"\b(farmers?|cultivators?|agricultur\w*|kisan)\b",
    "student": r"\b(students?|studying|pursuing|enrolled in)\b",
    "fisherman": r"\bfisher\w*\b",
    "artisan": r"\b(artisans?|weavers?|craftsm[ae]n|handloom)\b",
    "construction_worker": r"\b(construction|building)\s+(and other construction\s+)?workers?\b",
    "street_vendor": r"\bstreet\s+vendors?\b",
    "unorganised_worker": r"\bunorgani[sz]ed\s+(sector\s+)?workers?\b",
    "ex_serviceman": r"\bex[- ]?servicem[ae]n\b",
    "entrepreneur": r"\b(entrepreneurs?|start-?ups?|msmes?)\b",
    "unemployed": r"\bunemployed\b",
}

NEG = re.compile(r"\b(not|no|neither|nor|except|excluding|ineligible|shall not|cannot)\b", re.I)
SOFT = re.compile(r"\b(preference|priority|preferred|relaxation|relaxed|reserved|reservation|quota)\b", re.I)
REQ = re.compile(r"\b(must|should|shall|eligible|applicant|beneficiar\w*|required|only|candidates?)\b", re.I)


@dataclass
class Criterion:
    attribute: str          # age | annual_income | gender | caste | state | bpl | disability | occupation | marital
    op: str                 # "<=", ">=", "in", "==", "range"
    value: object           # number, (lo, hi), list, bool
    sentence: str           # provenance: the official text it came from
    source_field: str = "Eligibility Criteria"
    parse_confidence: float = 0.9


@dataclass
class SchemeRules:
    scheme_id: int
    name: str
    groups: list = field(default_factory=list)       # list[list[Criterion]]: AND over groups, OR inside a group
    manual_checks: list = field(default_factory=list)  # requirement sentences we could not check automatically
    for_organisations: bool = False                      # NGO / institution / company schemes, not for individuals

    @property
    def n_criteria(self):
        return sum(len(g) for g in self.groups)

    def to_dict(self):
        return {"scheme_id": self.scheme_id, "name": self.name, "for_organisations": self.for_organisations,
                "groups": [[asdict(c) for c in g] for g in self.groups], "manual_checks": self.manual_checks}


# ----------------------------------------------------------------------------- helpers
def split_sentences(text: str):
    if not isinstance(text, str):
        return []
    text = re.sub(r"[*>#]+", " ", text)
    parts = []
    for line in re.split(r"\n+", text):
        parts += re.split(r"(?<!Rs)(?<!No)(?<!i\.e)(?<!e\.g)\.\s+(?=[A-Z(])", line)
    out = [re.sub(r"\s+", " ", p).strip(" -•\t") for p in parts]
    return [p for p in out if len(p) > 8]


AMOUNT = re.compile(
    r"(?:rs\.?|inr|₹)\s*([\d,]+(?:\.\d+)?)\s*(lakhs?|lacs?|lac|crores?|thousand)?"
    r"|([\d,]+(?:\.\d+)?)\s*(lakhs?|lacs?|crores?)", re.I)


def _to_rupees(num: str, unit: str | None):
    num = float(num.replace(",", "")) if num.replace(",", "").replace(".", "").isdigit() else None
    if num is None:
        return None
    unit = (unit or "").lower()
    if unit.startswith("lakh") or unit.startswith("lac"):
        num *= 1e5
    elif unit.startswith("crore"):
        num *= 1e7
    elif unit == "thousand":
        num *= 1e3
    return num


def parse_amounts(s: str):
    vals = []
    for m in AMOUNT.finditer(s):
        num, unit = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        v = _to_rupees(num, unit)
        if v and v >= 1000:
            vals.append((v, m.start()))
    return vals


# ----------------------------------------------------------------------------- per-attribute extractors
def _income(s, low):
    if "income" not in low or "income tax" in low and "income" not in low.replace("income tax", ""):
        return []
    amts = parse_amounts(s)
    if not amts:
        return []
    monthly = bool(re.search(r"per\s+month|monthly|/\s*month|p\.?m\.?\b", low))
    annual_given = bool(re.search(r"per\s+annum|annual|yearly|per\s+year|p\.?a\.?\b", low))
    # If both monthly and annual amounts appear ("Rs 4,000 per month or Rs 48,000 per annum"), take the largest
    # (the annual one); if only monthly, convert x12.
    v = max(a for a, _ in amts)
    if monthly and not annual_given:
        v *= 12
    if re.search(r"(at least|minimum|more than|above|exceeds?)\s", low) and not re.search(
            r"(not|n't)\s+(be\s+)?(more than|above|exceed)", low) and not re.search(
            r"(less than|below|up ?to|upto|not exceed|within|maximum|ceiling|limit)", low):
        return [Criterion("annual_income", ">=", v, s, parse_confidence=0.75)]
    return [Criterion("annual_income", "<=", v, s, parse_confidence=0.9)]


AGE_CTX = re.compile(r"\b(age|aged|years? old|years? of age)\b", re.I)


def _normalise_comparatives(low):
    low = re.sub(r"(?:not|n't)\s+(?:be\s+)?less than", "at least", low)
    low = re.sub(r"(?:not|n't)\s+(?:be\s+)?(?:more than|above|over|exceed(?:ing)?)", "up to", low)
    return low


def _age(s, low):
    low = _normalise_comparatives(low)
    if not AGE_CTX.search(low) or re.search(r"resid\w*|domicile|experience|service of|stay", low) and not re.search(r"\bage", low):
        return []
    m = re.search(r"(?:more than|above|over|at least)\s*(\d{1,2})\s*years?\s*(?:of age\s*)?and\s*(?:less than|below|under|up ?to)\s*(\d{1,3})", low) or \
        re.search(r"between\s*(\d{1,2})\s*(?:years?)?(?:\s*\([^)]*\))?\s*(?:and|to|-|–)\s*(\d{1,3})", low) or \
        re.search(r"(\d{1,2})\s*(?:-|–|to)\s*(\d{1,2})\s*years", low)
    if m:
        lo, hi = int(m.group(1)), int(m.group(2))
        if 0 < lo < hi <= 100:
            return [Criterion("age", "range", [lo, hi], s, parse_confidence=0.9)]
    out = []
    m = re.search(r"(?:above|over|more than|at least|minimum(?: age)?(?: of| is)?|not less than|attained(?: the age of)?|completed)\s*(\d{1,2})\s*years", low) \
        or re.search(r"(\d{1,2})\s*years?\s*(?:of age\s*)?(?:or|and)\s*(?:above|more|older)", low)
    if m and 0 < int(m.group(1)) <= 100:
        out.append(Criterion("age", ">=", int(m.group(1)), s, parse_confidence=0.85))
    m = re.search(r"(?:below|under|less than|not more than|maximum(?: age)?(?: of| is| limit)?|not exceed(?:ing)?|up ?to|upper age limit(?: of| is)?)\s*(\d{1,2})\s*years", low) \
        or re.search(r"(\d{1,2})\s*years?\s*(?:of age\s*)?(?:or|and)\s*(?:below|less|younger)", low)
    if m and 0 < int(m.group(1)) <= 100:
        out.append(Criterion("age", "<=", int(m.group(1)), s, parse_confidence=0.85))
    return out


def _categorical(s, low):
    out = []
    negated = bool(NEG.search(low))
    soft = bool(SOFT.search(low))
    if negated or soft:
        return out
    if re.search(r"\b(women|woman|female|girls?|widows?|mothers?|daughters?|ladies)\b", low) and not re.search(r"\b(men|male|boys?)\b", low):
        out.append(Criterion("gender", "==", "female", s, parse_confidence=0.8))
    if re.search(r"\btransgender", low):
        out.append(Criterion("gender", "==", "transgender", s, parse_confidence=0.8))
    if re.search(r"\bwidows?\b", low):
        out.append(Criterion("marital", "==", "widow", s, parse_confidence=0.85))
    castes = set()
    if re.search(r"\bscheduled castes?\b|\bsc\b", low): castes.add("SC")
    if re.search(r"\bscheduled tribes?\b|\bst\b(?!\.)", low): castes.add("ST")
    if re.search(r"\bobc\b|other backward class", low): castes.add("OBC")
    if re.search(r"\bews\b|economically weaker section", low): castes.add("EWS")
    if castes and "general" not in low:
        out.append(Criterion("caste", "in", sorted(castes), s, parse_confidence=0.8))
    if re.search(r"below poverty line|\bbpl\b", low):
        out.append(Criterion("bpl", "==", True, s, parse_confidence=0.85))
    if re.search(r"disab|divyang|handicap", low):
        m = re.search(r"(\d{2})\s*%", low)
        out.append(Criterion("disability", ">=", int(m.group(1)) if m else 40, s, parse_confidence=0.8))
    occ = [k for k, p in OCCUPATIONS.items() if re.search(p, low)]
    if re.search(r"\b(children|child|wards?|sons?|daughters?|dependents?|famil(?:y|ies)) of\b", low):
        occ = [o for o in occ if o == "student"]  # the occupation belongs to the parent, not the applicant
    if re.search(r"\bgirl child(ren)?\b|\bchild(ren)?\b.*\b(below|under|less than)\s*\d+", low) and not any(c.attribute == "age" for c in out):
        out.append(Criterion("age", "<=", 18, s, parse_confidence=0.7))
    if occ and REQ.search(low):
        out.append(Criterion("occupation", "in", occ, s, parse_confidence=0.7))
    return out


def _domicile(s, low):
    if not re.search(r"\b(resident|domicile|native|residing|permanent)\b", low):
        return []
    found = sorted({v for k, v in STATE_ALIASES.items() if re.search(r"\b" + re.escape(k) + r"\b", low)})
    if found and not NEG.search(low):
        return [Criterion("state", "in", found, s, parse_confidence=0.9)]
    return []


# ----------------------------------------------------------------------------- main
def parse_scheme(scheme_id: int, row) -> SchemeRules:
    sr = SchemeRules(scheme_id, row["Scheme Name"])
    # 1. State from the dataset's State field (structured metadata, highest confidence)
    try:
        states = ast.literal_eval(row["State"]) if isinstance(row["State"], str) else ["All"]
    except Exception:
        states = ["All"]
    states = [s for s in states if s != "All"]
    if states:
        sr.groups.append([Criterion("state", "in", states, f"Scheme is offered by: {', '.join(states)}",
                                    source_field="State", parse_confidence=0.98)])
    have_state = bool(states)
    # 2. Each eligibility sentence
    for s in split_sentences(row.get("Eligibility Criteria", "")):
        low = s.lower()
        if SOFT.search(low):
            continue  # "priority / preference will be given to ..." is not a hard requirement
        crits = _income(s, low) + _age(s, low) + _categorical(s, low)
        if not have_state:
            crits += _domicile(s, low)
        # de-duplicate attributes inside one sentence
        seen, uniq = set(), []
        for c in crits:
            if (c.attribute, c.op) not in seen:
                seen.add((c.attribute, c.op))
                uniq.append(c)
        # a role we cannot verify automatically (e.g. "coir worker", "member of a cooperative") must not be
        # silently dropped just because the same sentence also contained something we could parse
        if uniq and REQ.search(low) and not any(c.attribute == "occupation" for c in uniq) and re.search(
                r"\b(workers?|employees?|members?|nominees?|holders?|owners?|labou?rers?|beneficiar(?:y|ies) of|"
                r"registered with|children of|wards of|passed|qualified)\b", low):
            sr.manual_checks.append(s)
        if uniq:
            if re.search(r"\bor\b", low) and len({c.attribute for c in uniq}) > 1:
                sr.groups.append(uniq)                 # OR-group
            else:
                sr.groups.extend([[c] for c in uniq])  # each is its own AND condition
        elif REQ.search(low) and len(s) < 400:
            sr.manual_checks.append(s)
    return sr


ORG = re.compile(r"\b(organi[sz]ations?|societ(?:y|ies)|ngos?|institutions?|universit(?:y|ies)|colleges|companies|company|"
                 r"trusts?|cooperatives?|panchayats?|municipal\w*|firms?|agencies|registered under)\b", re.I)
PERSON = re.compile(r"\b(applicant|individual|citizen|person|student|farmer|women|woman|girl|child|worker|resident|he|she|"
                    r"his|her|aged|years of age|family)\b", re.I)


def _merge(groups):
    """Merge repeated single conditions on the same attribute (e.g. two 'must be a farmer' lines)."""
    merged, index = [], {}
    for g in groups:
        if len(g) == 1:
            c = g[0]
            key = (c.attribute, c.op)
            if key in index:
                old = merged[index[key]][0]
                if c.op == "<=":
                    old.value = min(old.value, c.value)
                elif c.op == ">=":
                    old.value = max(old.value, c.value)
                continue
            index[key] = len(merged)
        merged.append(g)
    return merged


def parse_all(df):
    out = []
    for i, r in df.iterrows():
        sr = parse_scheme(i, r)
        sr.groups = _merge(sr.groups)
        text = str(r.get("Eligibility Criteria", ""))
        sr.for_organisations = len(ORG.findall(text)) >= 2 and len(PERSON.findall(text)) <= 1
        out.append(sr)
    return out


def _unused_parse_all(df):
    return [parse_scheme(i, r) for i, r in df.iterrows()]
