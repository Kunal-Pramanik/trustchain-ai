"""
Tamper-evident audit trail (the "chain" in TrustChain).

Every decision, outcome and trust update is appended as a JSON record whose hash covers the
record AND the previous record's hash. Changing any old record breaks every hash after it, so
anyone can verify that the audit trail was not edited after the fact.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone

GENESIS = "0" * 64


def _digest(seq, kind, payload, prev_hash, ts):
    body = json.dumps({"seq": seq, "type": kind, "payload": payload, "prev_hash": prev_hash, "ts": ts},
                      sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(body.encode()).hexdigest()


class Ledger:
    def __init__(self, path: str | None = None):
        self.path = path
        self.records = []
        if path and os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                self.records = [json.loads(l) for l in f if l.strip()]

    @property
    def head(self):
        return self.records[-1]["hash"] if self.records else GENESIS

    def append(self, kind: str, payload: dict) -> dict:
        seq = len(self.records)
        ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
        rec = {"seq": seq, "type": kind, "ts": ts, "prev_hash": self.head, "payload": payload}
        rec["hash"] = _digest(seq, kind, payload, rec["prev_hash"], ts)
        
        if self.path:  # write to disk first, so memory and file never disagree if writing fails
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
        self.records.append(rec)
        return rec

    def verify(self, records=None):
        """Returns (ok, first_bad_seq, message)."""
        prev = GENESIS
        for r in (records if records is not None else self.records):
            if r["prev_hash"] != prev:
                return False, r["seq"], f"record {r['seq']}: link to previous record is broken"
            if _digest(r["seq"], r["type"], r["payload"], r["prev_hash"], r["ts"]) != r["hash"]:
                return False, r["seq"], f"record {r['seq']}: content was modified after it was written"
            prev = r["hash"]
        return True, None, f"all {len(records if records is not None else self.records)} records intact"

    def find(self, decision_id: str):
        for r in self.records:
            if r["type"] == "decision" and r["payload"].get("decision_id") == decision_id:
                return r
        return None

    def reset(self):
        self.records = []
        if self.path and os.path.exists(self.path):
            os.remove(self.path)
