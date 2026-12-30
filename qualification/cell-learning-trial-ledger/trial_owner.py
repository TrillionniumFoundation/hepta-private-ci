"""Immutable trial allowances in the existing Cell owner's SQLite authority."""

from dataclasses import asdict
import hashlib
import json
import time

from trial_contract import (CellError, PendingTrial, PolicyCellOwner, TrialAdmission,
    TrialMeter, _bounded_json, _hex, _token, component_bindings, digest,
    make_envelope, training_costs, trial_request, validate_outcome)
from hepta_cells.component_types import RequestConflict


TABLES = ("learning_trial_meta_v1", "learning_trial_budget_v1", "learning_trials_v1", "learning_trial_history_v1")


class TrialCellOwner(PolicyCellOwner):
    """Trusted callbacks execute only after a durable full-vector reservation."""

    def __init__(self, database, *, trial_envelope=None, admitted_components=None, trial_admit=None, **kwargs):
        self._trial_ready = False
        self._policy_migration_requested = False
        self.trial_admit = trial_admit
        super().__init__(database, **kwargs)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS learning_trial_meta_v1(
                singleton INTEGER PRIMARY KEY CHECK(singleton=1), envelope TEXT NOT NULL, digest TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS learning_trial_budget_v1(
                meter TEXT PRIMARY KEY, total INTEGER NOT NULL, held INTEGER NOT NULL, charged INTEGER NOT NULL,
                CHECK(total>0 AND held>=0 AND charged>=0 AND held+charged<=total));
            CREATE TABLE IF NOT EXISTS learning_trials_v1(
                trial_id TEXT PRIMARY KEY, work_digest TEXT NOT NULL UNIQUE, request_digest TEXT NOT NULL,
                request TEXT NOT NULL, admission TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('pending','completed','failed')), receipt TEXT,
                CHECK((status='pending' AND receipt IS NULL) OR (status!='pending' AND receipt IS NOT NULL)));
            CREATE TABLE IF NOT EXISTS learning_trial_history_v1(
                trial_id TEXT NOT NULL, event_key TEXT NOT NULL, kind TEXT NOT NULL, record TEXT NOT NULL,
                PRIMARY KEY(trial_id,event_key), FOREIGN KEY(trial_id) REFERENCES learning_trials_v1(trial_id));
        """)
        self._begin()
        try:
            saved = self.db.execute("SELECT * FROM learning_trial_meta_v1 WHERE singleton=1").fetchone()
            supplied = make_envelope(self, trial_envelope, admitted_components) if trial_envelope is not None else None
            if saved is None:
                if supplied is None or any(self.db.execute("SELECT 1 FROM " + table + " LIMIT 1").fetchone() for table in TABLES[1:]):
                    raise CellError("a new trial ledger requires its original immutable admission envelope")
                self._trial_envelope = supplied
                self.db.execute("INSERT INTO learning_trial_meta_v1 VALUES(1,?,?)", (_bounded_json(supplied), digest(supplied)))
                for name, meter in supplied["meters"].items():
                    self.db.execute("INSERT INTO learning_trial_budget_v1 VALUES(?,?,0,0)", (name, meter["total_calls"]))
            else:
                self._trial_envelope = json.loads(saved["envelope"])
                if saved["digest"] != digest(self._trial_envelope) or (supplied is not None and supplied != self._trial_envelope):
                    raise CellError("trial allowance cannot be replaced or replenished")
            self._verify_accounting()
            self.db.commit()
            self._trial_ready = True
        except BaseException:
            self.db.rollback()
            self.close()
            raise

    def _begin(self):
        super()._begin()
        if self._trial_ready and self._policy_migration_requested and self.db.execute("SELECT 1 FROM learning_trials_v1 WHERE status='pending' LIMIT 1").fetchone():
            self.db.rollback()
            raise PendingTrial("unresolved learning work blocks policy migration")

    def _policy_snapshot(self):
        result = super()._policy_snapshot()
        if self._trial_ready:
            result["trial_allowance_digest"] = digest(self._trial_envelope)
        return result

    def _owned_rows_digest(self):
        checksum = hashlib.sha256(super()._owned_rows_digest().encode())
        if self._trial_ready:
            for name in TABLES:
                checksum.update(name.encode() + b"\0")
                for row in self.db.execute("SELECT * FROM " + name + " ORDER BY rowid"):
                    raw = json.dumps(list(row), separators=(",", ":"), allow_nan=False).encode()
                    checksum.update(len(raw).to_bytes(8, "big") + raw)
        return checksum.hexdigest()

    def migrate_policy(self, *args, **kwargs):
        self._policy_migration_requested = True
        try:
            return super().migrate_policy(*args, **kwargs)
        finally:
            self._policy_migration_requested = False

    def _verify_accounting(self):
        meters = self._trial_envelope["meters"]
        expected = {name: {"total": meter["total_calls"], "held": 0, "charged": 0} for name, meter in meters.items()}
        rows = self.db.execute("SELECT * FROM learning_trials_v1").fetchall()
        if len(rows) > self._trial_envelope["max_trials"]:
            raise CellError("retained trial history exceeds its original capacity")
        for row in rows:
            request = json.loads(row["request"])
            if digest(request) != row["request_digest"] or request["allowance_digest"] != digest(self._trial_envelope):
                raise CellError("trial history differs from its original request or allowance")
            if row["status"] == "pending":
                values, field = request["maximum"], "held"
            else:
                receipt = json.loads(row["receipt"])
                values, field = receipt["outcome"]["issued"], "charged"
                validate_outcome(receipt["outcome"], row["request_digest"], request["maximum"], meters)
            for name in meters:
                expected[name][field] += values[name]
        actual = {row["meter"]: {key: row[key] for key in ("total", "held", "charged")}
                  for row in self.db.execute("SELECT * FROM learning_trial_budget_v1")}
        if actual != expected:
            raise CellError("persisted budget no longer accounts for every retained trial")

    def allowance(self):
        self._begin()
        try:
            result = {"envelope_digest": digest(self._trial_envelope), "meters": {
                row["meter"]: {"total": row["total"], "held": row["held"], "charged": row["charged"],
                    "available": row["total"] - row["held"] - row["charged"]}
                for row in self.db.execute("SELECT * FROM learning_trial_budget_v1 ORDER BY meter")}}
            self.db.commit()
            return result
        except BaseException:
            self.db.rollback()
            raise

    def trial_receipt(self, trial_id):
        _token(trial_id)
        row = self.db.execute("SELECT receipt FROM learning_trials_v1 WHERE trial_id=?", (trial_id,)).fetchone()
        return json.loads(row["receipt"]) if row and row["receipt"] is not None else None

    def _prior(self, trial_id, request_digest):
        row = self.db.execute("SELECT * FROM learning_trials_v1 WHERE trial_id=?", (trial_id,)).fetchone()
        if row and row["request_digest"] != request_digest:
            raise RequestConflict("trial ID already binds another exact request")
        return row

    def _event(self, trial_id, event_key, kind, record):
        bound = self._trial_envelope["max_trials"] * (2 + 2 * self._trial_envelope["max_readbacks"])
        if self.db.execute("SELECT count(*) FROM learning_trial_history_v1").fetchone()[0] >= bound:
            raise CellError("bounded retained trial history is full")
        self.db.execute("INSERT INTO learning_trial_history_v1 VALUES(?,?,?,?)",
                        (trial_id, event_key, kind, _bounded_json(record, 16384)))

    def run_trial(self, trial_id, source, work, maximum, profile, components, learning, execute):
        request, request_digest = trial_request(self, trial_id, source, work, maximum, profile, components, learning)
        prior = self._prior(trial_id, request_digest)
        if prior:
            if prior["status"] == "pending":
                raise PendingTrial("reserved work must be read back, never automatically reinvoked")
            return json.loads(prior["receipt"])
        admission = TrialAdmission(digest(source), request["work_digest"], request_digest, profile,
            self._trial_envelope["admission_authority_digest"], self._trial_envelope["evaluator_digest"])
        frozen = asdict(admission)
        if not callable(execute) or self.trial_admit is None or self.trial_admit(admission) is not True or asdict(admission) != frozen:
            raise CellError("trusted host did not admit this exact bounded trial")
        self._begin()
        try:
            prior = self._prior(trial_id, request_digest)
            if prior:
                if prior["status"] != "pending":
                    self.db.commit()
                    return json.loads(prior["receipt"])
                raise PendingTrial("another writer already reserved this trial; use exact readback")
            if self._policy_snapshot() != request["source"]:
                raise CellError("trial predecessor or registered cohort is stale")
            bindings, caps = component_bindings(self, components, admitted=True)
            if bindings != request["components"] or any(caps[name] != self._trial_envelope["semantic_caps"][name] for name in caps):
                raise CellError("trial component changed during admission")
            rows = self.db.execute("SELECT * FROM learning_trials_v1").fetchall()
            if len(rows) >= self._trial_envelope["max_trials"]:
                raise CellError("trial capacity exhausted; failures are retained")
            for row in rows:
                if row["work_digest"] == request["work_digest"]:
                    raise RequestConflict("same work cannot be retried under another trial ID or policy epoch")
                if row["status"] == "pending" and set(json.loads(row["request"])["components"]) & set(components):
                    raise PendingTrial("unresolved work reserves the same logical Cell across all run IDs")
            for name, amount in request["maximum"].items():
                changed = self.db.execute("UPDATE learning_trial_budget_v1 SET held=held+? WHERE meter=? AND total-held-charged>=?", (amount, name, amount)).rowcount
                if changed != 1:
                    raise CellError("full declared maximum does not fit the remaining allowance")
            self.db.execute("INSERT INTO learning_trials_v1 VALUES(?,?,?,?,?,'pending',NULL)",
                (trial_id, request["work_digest"], request_digest, _bounded_json(request), _bounded_json(frozen)))
            self._event(trial_id, "reserve", "reserved", {"request_digest": request_digest, "maximum": request["maximum"]})
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise
        meter = TrialMeter(self._trial_envelope["meters"], request["maximum"])
        wall, cpu = time.perf_counter_ns(), time.process_time_ns()
        result, error, status = None, None, "completed"
        try:
            result = json.loads(_bounded_json(execute(meter), 32768))
        except Exception as failure:
            error, status = {"type": type(failure).__name__, "message": str(failure)[:512]}, "failed"
        outcome = {"request_digest": request_digest, "status": status, "issued": meter.issued,
            "returned_successfully": meter.returned_successfully, "result": result, "error": error,
            "wall_ns": time.perf_counter_ns() - wall, "process_cpu_ns": time.process_time_ns() - cpu,
            **meter.sequence_record()}
        return self._settle(trial_id, request_digest, outcome, {"kind": "synchronous instrumented return"})

    def _settle(self, trial_id, request_digest, outcome, evidence, readback_end=None):
        self._begin()
        try:
            row = self._prior(trial_id, request_digest)
            if row is None:
                raise CellError("unknown trial")
            if row["status"] != "pending":
                saved = json.loads(row["receipt"])
                if saved["outcome"] != outcome:
                    raise RequestConflict("terminal trial already has another exact measured outcome")
                self.db.commit()
                return saved
            request = json.loads(row["request"])
            outcome = validate_outcome(outcome, request_digest, request["maximum"], self._trial_envelope["meters"])
            training_steps = training_costs(self._trial_envelope, outcome["issued"])
            if any(value > request["learning"].get(cell, {}).get("train_steps", 0) or
                   value > self._trial_envelope["semantic_caps"][cell]["max_train_steps"] for cell, value in training_steps.items()):
                raise CellError("issued invocation sequence exceeds admitted training steps")
            for name, maximum in request["maximum"].items():
                self.db.execute("UPDATE learning_trial_budget_v1 SET held=held-?,charged=charged+? WHERE meter=?", (maximum, outcome["issued"][name], name))
            receipt = {"schema": "hepta.learning-trial-receipt.v1", "trial_id": trial_id,
                "request_digest": request_digest, "work_digest": row["work_digest"],
                "allowance_digest": request["allowance_digest"], "admission": json.loads(row["admission"]),
                "maximum_reserved": request["maximum"], "outcome": outcome,
                "training_steps_reserved": request["training_steps_reserved"], "training_steps_issued": training_steps,
                "released_proven_unused": {name: maximum - outcome["issued"][name] for name, maximum in request["maximum"].items()},
                "evidence": evidence, "timing_scope": "instrumented callback wall/process CPU; excludes admission, SQLite settlement and child CPU",
                "adoption_authority": False}
            self.db.execute("UPDATE learning_trials_v1 SET status=?,receipt=? WHERE trial_id=?", (outcome["status"], _bounded_json(receipt), trial_id))
            if readback_end is not None:
                self._event(trial_id, readback_end, "readback-end", {"status": "terminal", "outcome_digest": digest(outcome)})
            self._event(trial_id, "terminal", "terminal", {"receipt_digest": digest(receipt)})
            self.db.commit()
            return receipt
        except BaseException:
            self.db.rollback()
            raise

    def reconcile_trial(self, trial_id, request_digest, readback_id, evidence_digest, readback):
        """Explicit trusted evidence read; this API cannot dispatch candidate work."""
        _token(trial_id)
        _token(readback_id)
        _hex(request_digest)
        _hex(evidence_digest)
        if not callable(readback):
            raise CellError("trial reconciliation requires an explicit evidence reader")
        start_key, end_key = "readback:" + readback_id + ":start", "readback:" + readback_id + ":end"
        self._begin()
        try:
            row = self._prior(trial_id, request_digest)
            if row is None:
                raise CellError("unknown trial")
            if row["status"] != "pending":
                self.db.commit()
                return json.loads(row["receipt"])
            prior = self.db.execute("SELECT 1 FROM learning_trial_history_v1 WHERE trial_id=? AND event_key=?", (trial_id, start_key)).fetchone()
            if prior:
                raise PendingTrial("this readback attempt was already recorded; a new explicit evidence read needs a new ID")
            attempts = self.db.execute("SELECT count(*) FROM learning_trial_history_v1 WHERE trial_id=? AND kind='readback-start'", (trial_id,)).fetchone()[0]
            if attempts >= self._trial_envelope["max_readbacks"]:
                raise PendingTrial("readback capacity exhausted; ambiguous reservation remains held")
            self._event(trial_id, start_key, "readback-start", {"request_digest": request_digest, "evidence_digest": evidence_digest})
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise
        outcome, failure = None, None
        try:
            outcome = readback(json.loads(row["request"]))
            if outcome is not None:
                request = json.loads(row["request"])
                outcome = validate_outcome(outcome, request_digest, request["maximum"], self._trial_envelope["meters"])
        except Exception as error:
            outcome, failure = None, {"type": type(error).__name__, "message": str(error)[:512]}
        if outcome is not None:
            return self._settle(trial_id, request_digest, outcome,
                {"kind": "explicit trusted readback", "readback_id": readback_id, "evidence_digest": evidence_digest}, end_key)
        self._begin()
        try:
            current = self._prior(trial_id, request_digest)
            if current["status"] != "pending":
                self._event(trial_id, end_key, "readback-end", {"status": "already-terminal", "receipt_digest": digest(json.loads(current["receipt"]))})
                self.db.commit()
                return json.loads(current["receipt"])
            self._event(trial_id, end_key, "readback-end", {"status": "unknown", "error": failure})
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise
        raise PendingTrial("readback did not establish a terminal outcome; full maximum remains reserved")
