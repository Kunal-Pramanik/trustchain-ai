"""
Source trust, learned from outcomes.

Each source key (e.g. "income_certificate", "income_certificate|stale", "self_declared") has a
Beta(alpha, beta) belief about how often that kind of source tells the truth.
  trust = alpha / (alpha + beta)
When an outcome shows a source was right, alpha grows; when it misled the decision, beta grows.
Starting values are modest priors an official might hold; the data then corrects them.
"""
from __future__ import annotations

import json
import os
from copy import deepcopy

PRIORS = {  # (alpha, beta) -> prior trust
    "aadhaar": (18, 2),                    # 0.90
    "income_certificate": (17, 3),         # 0.85
    "income_certificate|stale": (17, 3),   # same prior: the system must DISCOVER staleness matters
    "bank_statement": (16, 4),             # 0.80
    "caste_certificate": (18, 2),
    "ration_card": (16, 4),
    "ration_card|stale": (16, 4),
    "disability_certificate": (18, 2),
    "land_record": (16, 4),
    "land_record|stale": (16, 4),
    "student_id": (17, 3),
    "spouse_death_certificate": (18, 2),
    "self_declared": (12, 8),              # 0.60
}
DEFAULT = (10, 10)


class TrustStore:
    def __init__(self, path: str | None = None):
        self.path = path
        self.ab = {k: list(v) for k, v in PRIORS.items()}
        self.history = []  # snapshots after each update, for the trust-over-time chart
        if path and os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                saved = json.load(f)
            self.ab.update({k: list(v) for k, v in saved.get("ab", {}).items()})
            self.history = saved.get("history", [])

    def trust(self, key: str) -> float:
        a, b = self.ab.get(key, DEFAULT)
        return a / (a + b)

    def evidence_count(self, key: str) -> float:
        a, b = self.ab.get(key, DEFAULT)
        return a + b

    def update(self, key: str, correct: float = 0.0, wrong: float = 0.0):
        a, b = self.ab.setdefault(key, list(DEFAULT))
        self.ab[key] = [a + correct, b + wrong]

    def snapshot(self, label=""):
        self.history.append({"label": label, **{k: round(self.trust(k), 4) for k in self.ab}})

    def table(self):
        return [{"source": k, "trust": self.trust(k), "alpha": a, "beta": b} for k, (a, b) in sorted(self.ab.items())]

    def copy(self):
        t = TrustStore()
        t.ab = deepcopy(self.ab)
        t.history = deepcopy(self.history)
        return t

    def save(self):
        if self.path:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump({"ab": self.ab, "history": self.history[-500:]}, f)

    def reset(self):
        self.ab = {k: list(v) for k, v in PRIORS.items()}
        self.history = []
        self.save()
