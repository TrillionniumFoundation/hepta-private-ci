# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Native control reservations, distinct from observed model Linear MACs."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import json
import time
from owner_metadata_v2 import wire
from host_backend import require, frozen


@contextmanager
def transaction(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise


def epoch():
    return Path("/proc/sys/kernel/random/boot_id").read_text().strip()


class WordLedger:
    def __init__(self, db, policy):
        self.db, self.policy = db, frozen(policy)
        p = self.policy
        fields = {"schema", "max_lifetime_call_slots", "transaction_wall_ns", "cleanup_reserve_ns"}
        require(type(p) is dict and set(p) == fields
                and p["schema"] == "ndu.hia.f64-word-budget.v1", "E_F64_COST_POLICY")
        require(all(type(p[k]) is int for k in fields - {"schema"})
                and 2 <= p["max_lifetime_call_slots"] <= 128
                and p["cleanup_reserve_ns"] == 5_000_000_000
                and 10_000_000_000 <= p["transaction_wall_ns"] <= 3_600_000_000_000,
                "E_F64_COST_POLICY")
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
                db.execute("INSERT INTO f64_policy VALUES(1,?)", (wire(p).decode(),))
            else:
                require(row["body"].encode() == wire(p), "E_F64_COST_POLICY_CHANGED")

    def _get(self, key):
        row = self.db.execute("SELECT body FROM f64_transactions WHERE stage_key=?", (key,)).fetchone()
        require(row is not None, "E_F64_COST_MISSING")
        return json.loads(row["body"])

    def _save(self, key, body):
        self.db.execute("UPDATE f64_transactions SET body=? WHERE stage_key=?",
                        (wire(body).decode(), key))

    def reserve(self, key, parent, lease, count, cap_ms, started_ns, boot):
        require(type(count) is int and 1 <= count <= 64, "E_F64_CALL_PLAN")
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

    def check_time(self, key):
        body = self._get(key)
        require(body["boot"] == epoch(), "E_F64_EPOCH")
        require(time.monotonic_ns() < body["deadline_ns"], "E_F64_DEADLINE")
        return body

    def guard(self, key):
        body = self.check_time(key)
        require(body["state"] not in ("unknown", "complete"), "E_F64_COST_STATE")
        return body

    def before_call(self, key, direction, lease, index, arguments):
        body = self.guard(key)
        require(direction in ("forward", "inverse") and body["state"] == direction,
                "E_F64_COST_PHASE")
        require(sha256(wire(lease)).hexdigest() == body["lease_sha256"], "E_F64_COST_LEASE")
        with transaction(self.db):
            body = self.guard(key)
            calls = self.calls(key)
            require(all(c["state"] == "complete" for c in calls), "E_F64_UNSETTLED_CALL")
            require(sum(c["direction"] == direction for c in calls) < body["per_direction_limit"],
                    "E_F64_DIRECTION_BUDGET")
            remaining = body["deadline_ns"] - time.monotonic_ns()
            require(remaining > body["cap_ms"] * 1_000_000
                    + self.policy["cleanup_reserve_ns"], "E_F64_CALL_DEADLINE")
            sequence = body["dispatches"]
            require(sequence < body["reserved_call_slots"], "E_F64_CALL_BUDGET")
            event = {"sequence": sequence, "direction": direction, "index": index,
                     "arguments": list(arguments), "state": "intent",
                     "actual_native_cpu_ns": None, "receipt": None}
            self.db.execute("INSERT INTO f64_calls VALUES(?,?,?)",
                            (key, sequence, wire(event).decode()))
            body["dispatches"] += 1
            self._save(key, body)
        return sequence

    def observation(self, key, sequence, receipt):
        # Save a returned observation even when a later deadline/value gate fails.
        with transaction(self.db):
            row = self.db.execute("SELECT body FROM f64_calls WHERE stage_key=? AND sequence=?",
                                  (key, sequence)).fetchone()
            require(row is not None, "E_F64_CALL_MISSING")
            event = json.loads(row["body"])
            require(event["state"] == "intent" and event["receipt"] is None,
                    "E_F64_CALL_DUPLICATE")
            event["receipt"] = frozen(receipt)
            self.db.execute("UPDATE f64_calls SET body=? WHERE stage_key=? AND sequence=?",
                            (wire(event).decode(), key, sequence))

    def after_call(self, key, sequence, receipt):
        with transaction(self.db):
            body = self._get(key)
            row = self.db.execute("SELECT body FROM f64_calls WHERE stage_key=? AND sequence=?",
                                  (key, sequence)).fetchone()
            require(row is not None, "E_F64_CALL_MISSING")
            event = json.loads(row["body"])
            require(event["state"] == "intent" and wire(event["receipt"]) == wire(receipt),
                    "E_F64_CALL_DUPLICATE")
            event["state"] = "complete"
            self.db.execute("UPDATE f64_calls SET body=? WHERE stage_key=? AND sequence=?",
                            (wire(event).decode(), key, sequence))
            body["completed"] += 1
            self._save(key, body)
        self.guard(key)

    def transition(self, key, state):
        body = self.guard(key)
        allowed = {"forward": {"await_decision"}, "await_decision": {"inverse", "complete"},
                   "inverse": {"complete"}}
        require(state in allowed.get(body["state"], set()), "E_F64_COST_TRANSITION")
        require(body["dispatches"] == body["completed"], "E_F64_UNSETTLED_CALL")
        n = body["per_direction_limit"]
        require(body["completed"] == (2 * n if body["state"] == "inverse" else n),
                "E_F64_INCOMPLETE_BATCH")
        with transaction(self.db):
            body = self.guard(key)
            body.update(state=state, last_transition_ns=time.monotonic_ns())
            # Unused inverse slots stay charged, never called actual work.
            self._save(key, body)

    def unknown(self, key):
        row = self.db.execute("SELECT body FROM f64_transactions WHERE stage_key=?", (key,)).fetchone()
        if row is not None:
            body = json.loads(row["body"])
            body["state"] = "unknown"
            self._save(key, body)

    def calls(self, key):
        return [json.loads(row["body"]) for row in self.db.execute(
            "SELECT body FROM f64_calls WHERE stage_key=? ORDER BY sequence", (key,))]

    def report(self, key):
        return {"schema": "ndu.hia.f64-word-cost.v1", **self._get(key),
                "calls": self.calls(key), "registered_linear_macs": None,
                "cost_scope": "word proposal control; model work needs a separate observed receipt"}
