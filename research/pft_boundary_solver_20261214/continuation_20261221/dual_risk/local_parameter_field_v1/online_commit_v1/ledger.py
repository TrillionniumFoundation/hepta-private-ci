"""Persistent research bank: pre-reserve, assess externally, then atomic CAS.

Single host / one trusted write API; no production owner authority or consensus.
"""
from contextlib import contextmanager
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import sqlite3

from contract import (ContractError, amounts, assessment, binding, canonical, digest,
                      exact, normalize_plan, rational, sha, snapshot, stable_id,
                      structural_reason)
from schema import DDL

APPLICATION_ID = 1906000123


class Bank:
    def __init__(self, path):
        self.path = Path(path).resolve()

    @classmethod
    def create(cls, path, identities, dimension, total_budget, total_eta):
        if type(dimension) is not int or not 1 <= dimension <= 128:
            raise ContractError("DIMENSION")
        b, eta = exact(total_budget), exact(total_eta)
        if b < 0 or eta < 0 or eta >= 1:
            raise ContractError("GLOBAL_BUDGET")
        meta = {"schema": "online_commit_v1", "binding": binding(identities),
                "dimension": dimension, "total_budget": rational(b),
                "total_eta": rational(eta), "accounting": "reserve_no_refund",
                "support_gamma": rational(Fraction(130, (1 << 53) - 130))}
        p = Path(path)
        fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        c = sqlite3.connect(p, isolation_level=None, timeout=5.0)
        try:
            c.execute("PRAGMA journal_mode=DELETE")
            c.execute("PRAGMA synchronous=FULL")
            c.execute("PRAGMA foreign_keys=ON")
            c.executescript("BEGIN IMMEDIATE;\n" + DDL)
            c.execute(f"PRAGMA application_id={APPLICATION_ID}")
            c.execute("PRAGMA user_version=1")
            c.execute("INSERT INTO configuration VALUES(1,?)", (canonical(meta),))
            genesis = snapshot(meta, 0, None, [])
            c.execute("INSERT INTO revisions VALUES(?,?,?)",
                      (0, genesis["bank_sha256"], canonical(genesis)))
            c.execute("INSERT INTO current_head VALUES(1,0,?)", (genesis["bank_sha256"],))
            c.execute("INSERT INTO budget_state VALUES(1,0,'0/1','0/1')")
            c.commit()
        finally:
            c.close()
        directory = os.open(p.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        return cls(path)

    def _connect(self):
        c = sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True,
                            isolation_level=None, timeout=5.0)
        c.row_factory = sqlite3.Row
        try:
            c.execute("PRAGMA foreign_keys=ON")
            c.execute("PRAGMA synchronous=FULL")
            c.execute("PRAGMA read_uncommitted=OFF")
            if (c.execute("PRAGMA journal_mode").fetchone()[0] != "delete"
                    or c.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID
                    or c.execute("PRAGMA user_version").fetchone()[0] != 1
                    or c.execute("PRAGMA synchronous").fetchone()[0] != 2):
                raise ContractError("DATABASE_PROFILE")
        except BaseException:
            c.close()
            raise
        return c

    @contextmanager
    def _transaction(self, write=False):
        c = self._connect()
        try:
            c.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            c.close()

    @staticmethod
    def _meta(c):
        return json.loads(c.execute("SELECT body FROM configuration WHERE id=1").fetchone()[0])

    @staticmethod
    def _budget(c):
        r = c.execute("SELECT * FROM budget_state WHERE id=1").fetchone()
        return {k: r[k] for k in ("reservation_revision", "reserved_risk", "allocated_eta")}

    @staticmethod
    def _snapshot(c, meta, revision=None):
        if revision is None:
            revision = c.execute("SELECT revision FROM current_head WHERE id=1").fetchone()[0]
        row = c.execute("SELECT * FROM revisions WHERE revision=?", (revision,)).fetchone()
        if row is None:
            raise ContractError("UNKNOWN_REVISION")
        obj = json.loads(row["body"])
        rebuilt = snapshot(meta, obj["revision"], obj["predecessor_sha256"], obj["cells"])
        if obj != rebuilt or row["digest"] != obj["bank_sha256"]:
            raise ContractError("SNAPSHOT_IDENTITY")
        return obj

    @staticmethod
    def _operation(c, operation_id, plan_sha256):
        stable_id(operation_id)
        sha(plan_sha256)
        row = c.execute("SELECT * FROM operations WHERE operation_id=?", (operation_id,)).fetchone()
        if row is not None:
            if row["plan_sha256"] != plan_sha256:
                raise ContractError("OPERATION_IDENTITY_CONFLICT")
            if digest(json.loads(row["plan"])) != plan_sha256:
                raise ContractError("STORED_PLAN_IDENTITY")
        return row

    @staticmethod
    def _status(row):
        if row is None:
            return {"state": "ABSENT"}
        return {"operation_id": row["operation_id"], "plan_sha256": row["plan_sha256"],
                "state": row["state"], "registration": json.loads(row["registration"]),
                "receipt": json.loads(row["receipt"]) if row["receipt"] else None}

    @staticmethod
    def _receipt(state, reason, current, plan, registration, budget):
        return {"state": state, "reason": reason, "operation_id": plan["operation_id"],
                "plan_sha256": digest(plan), "registration": registration,
                "revision": current["revision"], "bank_sha256": current["bank_sha256"],
                "support_sha256": current["support_sha256"], "spent": current["spent"],
                "committed_eta": current["committed_eta"], "budget": budget,
                "cell_count": len(current["cells"])}

    def register(self, value, _test_hook=None):
        hook = _test_hook or (lambda stage: None)
        with self._transaction(write=True) as c:
            meta = self._meta(c)
            plan = normalize_plan(value, meta["dimension"])
            identity = digest(plan)
            old = self._operation(c, plan["operation_id"], identity)
            if old is not None:
                return json.loads(old["registration"])
            current, budget = self._snapshot(c, meta), self._budget(c)
            risk, eta = amounts(plan["cells"])
            reason = structural_reason(meta, current, plan)
            if reason is None and exact(budget["reserved_risk"]) + risk > exact(meta["total_budget"]):
                reason = "GLOBAL_RISK_RESERVATION"
            if reason is None and exact(budget["allocated_eta"]) + eta > exact(meta["total_eta"]):
                reason = "GLOBAL_ETA_RESERVATION"
            accepted = reason is None
            if accepted:
                budget = {"reservation_revision": budget["reservation_revision"] + 1,
                          "reserved_risk": rational(exact(budget["reserved_risk"]) + risk),
                          "allocated_eta": rational(exact(budget["allocated_eta"]) + eta)}
                c.execute("UPDATE budget_state SET reservation_revision=?,reserved_risk=?,allocated_eta=? WHERE id=1",
                          tuple(budget[k] for k in ("reservation_revision", "reserved_risk", "allocated_eta")))
                hook("register_after_budget_update")
            registration = {
                "operation_id": plan["operation_id"], "plan_sha256": identity,
                "accepted": accepted, "reason": reason,
                "reservation_revision": budget["reservation_revision"] if accepted else None,
                "risk_reserved": rational(risk) if accepted else "0/1",
                "eta_allocated": rational(eta) if accepted else "0/1",
                "observed_bank_sha256": current["bank_sha256"], "budget_after": budget,
            }
            state = "PENDING" if accepted else "REJECTED"
            receipt = None if accepted else self._receipt(state, reason, current, plan, registration, budget)
            c.execute("INSERT INTO operations VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                      (plan["operation_id"], identity, canonical(plan), state,
                       registration["reservation_revision"], registration["risk_reserved"],
                       registration["eta_allocated"], canonical(registration), None, None,
                       canonical(receipt) if receipt is not None else None))
            hook("register_after_operation_insert")
        hook("register_after_commit_before_ack")
        return registration

    def lookup(self, operation_id, plan_sha256):
        with self._transaction() as c:
            return self._status(self._operation(c, operation_id, plan_sha256))

    def view(self, expected_binding, revision=None, expected_bank_sha256=None):
        with self._transaction() as c:
            meta = self._meta(c)
            if binding(expected_binding) != meta["binding"]:
                raise ContractError("READER_BINDING")
            current = self._snapshot(c, meta, revision)
            if expected_bank_sha256 is not None and sha(expected_bank_sha256) != current["bank_sha256"]:
                raise ContractError("READER_BANK")
            return {"bank": current, "budget": self._budget(c)}

    def finish(self, operation_id, plan_sha256, action, evidence=None, payloads=None, _test_hook=None):
        if action not in ("commit", "abort"):
            raise ContractError("EXPLICIT_ACTION_REQUIRED")
        hook = _test_hook or (lambda stage: None)
        with self._transaction(write=True) as c:
            hook("after_begin")
            row = self._operation(c, operation_id, plan_sha256)
            if row is None:
                raise ContractError("UNREGISTERED_PLAN")
            plan = json.loads(row["plan"])
            if action == "commit":
                finish_sha, decoded = assessment(plan_sha256, evidence, payloads, plan)
            else:
                if evidence is not None or payloads is not None:
                    raise ContractError("ABORT_HAS_NO_ASSESSMENT")
                finish_sha, decoded = digest({"action": "abort"}), {}
            if row["state"] != "PENDING":
                if (row["state"] in ("COMMITTED", "REJECTED") and action == "commit"
                        and row["finish_sha256"] is not None and row["finish_sha256"] != finish_sha):
                    raise ContractError("FINISH_IDENTITY_CONFLICT")
                return json.loads(row["receipt"])
            meta, budget = self._meta(c), self._budget(c)
            current = self._snapshot(c, meta)
            if row["reservation_revision"] is None:
                raise ContractError("MISSING_RESERVATION")
            registration = json.loads(row["registration"])
            reason = "EXPLICIT_ABORT" if action == "abort" else (
                "ASSESSMENT_FAILED" if not evidence["passed"] else structural_reason(meta, current, plan))
            state = "ABORTED" if action == "abort" else ("REJECTED" if reason else "COMMITTED")
            if state == "COMMITTED":
                for identity, raw in decoded.items():
                    c.execute("INSERT OR IGNORE INTO payloads VALUES(?,?)", (identity, raw))
                    if c.execute("SELECT body FROM payloads WHERE digest=?", (identity,)).fetchone()[0] != raw:
                        raise ContractError("STORED_PAYLOAD_IDENTITY")
                cells = current["cells"] + [
                    dict(cell, operation_id=operation_id, plan_sha256=plan_sha256,
                         assessment_sha256=evidence["assessment_sha256"],
                         reservation_revision=row["reservation_revision"]) for cell in plan["cells"]]
                new = snapshot(meta, current["revision"] + 1, current["bank_sha256"], cells)
                if exact(new["spent"]) > exact(budget["reserved_risk"]):
                    raise ContractError("ACTIVE_RISK_EXCEEDS_RESERVATION")
                c.execute("INSERT INTO revisions VALUES(?,?,?)",
                          (new["revision"], new["bank_sha256"], canonical(new)))
                hook("after_snapshot_insert")
                changed = c.execute("UPDATE current_head SET revision=?,digest=? WHERE id=1 AND revision=? AND digest=?",
                                    (new["revision"], new["bank_sha256"],
                                     current["revision"], current["bank_sha256"])).rowcount
                if changed != 1:
                    raise ContractError("CAS_CONFLICT")
                hook("after_head_update")
                current = new
            receipt = self._receipt(state, reason, current, plan, registration, budget)
            c.execute("UPDATE operations SET state=?,finish_sha256=?,evidence=?,receipt=? WHERE operation_id=?",
                      (state, finish_sha, canonical(evidence) if evidence else None,
                       canonical(receipt), operation_id))
            hook("after_terminal_update")
        hook("after_commit_before_ack")
        return receipt

    def export(self):
        with self._transaction() as c:
            meta = self._meta(c)
            rows = c.execute("SELECT * FROM operations ORDER BY operation_id").fetchall()
            operations = []
            for row in rows:
                item = dict(row)
                for key in ("plan", "registration", "evidence", "receipt"):
                    item[key] = json.loads(item[key]) if item[key] is not None else None
                operations.append(item)
            payloads = [{"sha256": row["digest"], "bytes": len(row["body"]),
                         "actual_sha256": hashlib.sha256(row["body"]).hexdigest()}
                        for row in c.execute("SELECT * FROM payloads ORDER BY digest")]
            revisions = [self._snapshot(c, meta, row[0])
                         for row in c.execute("SELECT revision FROM revisions ORDER BY revision")]
            return {"configuration": meta, "head": self._snapshot(c, meta),
                    "budget": self._budget(c), "operations": operations,
                    "revisions": revisions, "payloads": payloads,
                    "integrity_check": [r[0] for r in c.execute("PRAGMA integrity_check")],
                    "foreign_key_check": [list(r) for r in c.execute("PRAGMA foreign_key_check")]}
