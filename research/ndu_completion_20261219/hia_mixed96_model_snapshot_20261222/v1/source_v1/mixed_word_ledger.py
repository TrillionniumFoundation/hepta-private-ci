"""Exactly 96 forward and 96 inverse word proposals in a new host namespace."""
from hashlib import sha256
import json
import time
from host_backend import require, frozen
from owner_metadata_v2 import wire
from word_ledger import WordLedger, transaction, epoch

POLICY = {"schema": "ndu.hia.mixed96-word-budget.v1", "max_lifetime_call_slots": 192,
          "transaction_wall_ns": 1_970_000_000_000, "cleanup_reserve_ns": 5_000_000_000}


class MixedWordLedger(WordLedger):
    """Reuse the original durable intent, receipt, transition and unknown protocol."""

    def __init__(self, db):
        self.db, self.policy = db, frozen(POLICY)
        db.executescript("""
            CREATE TABLE IF NOT EXISTS f64_policy(id INTEGER PRIMARY KEY CHECK(id=1), body TEXT);
            CREATE TABLE IF NOT EXISTS f64_transactions(stage_key TEXT PRIMARY KEY, body TEXT);
            CREATE TABLE IF NOT EXISTS f64_calls(stage_key TEXT, sequence INTEGER, body TEXT,
                PRIMARY KEY(stage_key,sequence));
        """)
        with transaction(db):
            row = db.execute("SELECT body FROM f64_policy WHERE id=1").fetchone()
            if row is None:
                require(not db.execute("SELECT 1 FROM head").fetchone(), "E_F64_NAMESPACE")
                db.execute("INSERT INTO f64_policy VALUES(1,?)", (wire(self.policy).decode(),))
            else:
                require(row["body"].encode() == wire(self.policy), "E_F64_COST_POLICY_CHANGED")

    def reserve(self, key, parent, lease, count, cap_ms, started_ns, boot):
        require(type(count) is int and count == 96 and type(cap_ms) is int and cap_ms == 10000,
                "E_MIXED96_CALL_PLAN")
        deadline = started_ns + self.policy["transaction_wall_ns"]
        require(boot == epoch() and time.monotonic_ns() < deadline, "E_F64_EPOCH")
        require(2 * count * cap_ms * 1_000_000 + self.policy["cleanup_reserve_ns"]
                <= deadline - time.monotonic_ns(), "E_F64_ROLLBACK_RESERVE")
        with transaction(self.db):
            rows = self.db.execute("SELECT body FROM f64_transactions").fetchall()
            total = sum(json.loads(r["body"])["reserved_call_slots"] for r in rows)
            require(total + 2 * count <= self.policy["max_lifetime_call_slots"],
                    "E_F64_LIFETIME_BUDGET")
            require(not self.db.execute("SELECT 1 FROM f64_transactions WHERE stage_key=?",
                                        (key,)).fetchone(), "E_F64_COST_REPLAY")
            body = {"stage_key": key, "parent_sha256": parent["artifact"]["sha256"],
                    "lease_sha256": sha256(wire(lease)).hexdigest(), "reserved_call_slots": 2 * count,
                    "per_direction_limit": count, "cap_ms": cap_ms, "boot": boot,
                    "started_ns": started_ns, "deadline_ns": deadline,
                    "state": "forward", "dispatches": 0, "completed": 0}
            self.db.execute("INSERT INTO f64_transactions VALUES(?,?)", (key, wire(body).decode()))

    def report(self, key):
        value = super().report(key)
        value.update(schema="ndu.hia.mixed96-word-cost.v1", words_per_direction=96,
                     unchanged_word_slots_are_still_calls=True)
        return value
