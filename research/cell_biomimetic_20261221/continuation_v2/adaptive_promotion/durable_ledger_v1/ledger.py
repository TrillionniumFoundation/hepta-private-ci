"""Whole-batch consumption and explicit recovery; never reissue an unknown scorer."""
from dataclasses import asdict
import json
import os
from bindings import PendingExecution, RequestConflict, digest, _token, _hex
from ledger_contract import canonical, batch_claims, partition, identity
from ledger_store import LedgerStore
from ledger_scoring import ScoringComponent


class Ledger(LedgerStore):
    def _bound(self, key, expected_protocol_digest):
        _hex(expected_protocol_digest)
        row = self._row(key)
        if row["protocol_digest"] != expected_protocol_digest:
            raise RequestConflict("operation differs from the retained protocol")
        return row

    def _payload(self, row):
        return dict(j=row["j"], request=row["request"], protocol_digest=row["protocol_digest"],
                    batch_digest=row["batch_digest"])

    def submit(self, key, expected_protocol_digest, batch):
        try:
            encoded = canonical(batch, 245760)
        except (ValueError, TypeError) as error:
            # Outside the raw-data interface, close eligibility rather than
            # letting a caller replace this failed submission under the same j.
            return self.abandon(key, expected_protocol_digest,
                                "unrepresentable-confirmation-" + type(error).__name__)
        self.owner._begin()
        try:
            row = self._bound(key, expected_protocol_digest)
            if row["batch"] is not None:
                if row["batch"] != encoded:
                    self._event("BATCH_CONFLICT", row["j"], dict(proposed_digest=digest(["batch", batch])))
                    self.db.commit()
                    raise RequestConflict("one submission only; rejected or partial samples cannot be replaced")
                self._event("BATCH_REPLAY", row["j"], dict(request=key))
                self.db.commit()
                return json.loads(row["submission"])
            if row["state"] != "RESERVED":
                raise PendingExecution("attempt cannot accept new confirmation data")
            spec, reservation = json.loads(row["protocol"]), json.loads(row["reservation"])
            try:
                errors, claims = batch_claims(batch, reservation, spec)
                parsed = True
            except ValueError as error:
                errors, claims, parsed = ["invalid_batch_contract:" + str(error)[:160]], [], False
            conflicts, consumed = [], 0
            for kind, source, name in claims:
                prior = self.db.execute("SELECT j FROM promotion_seen WHERE kind=? AND name=?",
                                        (kind, name)).fetchone()
                if prior is not None:
                    conflicts.append(dict(kind=kind, source=source, name=name, first_attempt=prior["j"]))
                else:
                    self.db.execute("INSERT INTO promotion_seen VALUES(?,?,?,?)", (kind, source, name, row["j"]))
                    consumed += 1
            if conflicts:
                errors.append("confirmation_receipt_or_unit_reused")
            bdigest = digest(["batch", batch])
            event = self._event("BATCH_RETAINED", row["j"], dict(batch_digest=bdigest, errors=errors,
                                                               new_receipt_claims=consumed, conflicts=len(conflicts)))
            result = dict(schema="hepta.adaptive-promotion.batch-receipt.v1",
                          j=row["j"], protocol_digest=row["protocol_digest"], batch_digest=bdigest,
                          accepted=not errors, attempt_spent=True, errors=errors,
                          claims_parsed=parsed, new_receipt_claims=consumed,
                          conflicts=conflicts, event=event)
            saved = canonical(result)
            self.db.execute("UPDATE promotion_attempts SET state=?,batch=?,batch_digest=?,submission=?,final=? WHERE j=?",
                            ("READY" if not errors else "REJECTED", encoded, bdigest, saved,
                             None if not errors else saved, row["j"]))
            self.db.commit()
            return result
        except BaseException:
            self.db.rollback()
            raise

    def execute(self, key, expected_protocol_digest, scorer):
        self.owner._begin()
        try:
            row = self._bound(key, expected_protocol_digest)
            if row["final"] is not None:
                self._event("FINAL_REPLAY", row["j"], dict(request=key))
                self.db.commit()
                return json.loads(row["final"])
            if row["state"] != "READY":
                raise PendingExecution("not a fresh complete batch; unknown execution is never repeated")
            spec = json.loads(row["protocol"])
            if scorer is None:
                raise ValueError("trusted prebound scorer required")
            _hex(scorer.identity)
            if scorer.identity != spec["scorer_digest"]:
                raise ValueError("trusted scorer differs from the pre-data binding")
            self.db.execute("UPDATE promotion_attempts SET state='CLAIMED' WHERE j=?", (row["j"],))
            self._event("EXECUTION_CLAIMED", row["j"], self._payload(row))
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise
        component = ScoringComponent(self, row["j"], spec, scorer)
        try:
            receipt = self.owner.step(partition(self.config, row["j"]), component,
                                      "confirmation", self._payload(row))
        except BaseException as error:
            self.owner._begin()
            try:
                self._event("OWNER_OUTCOME_UNCERTAIN", row["j"], dict(error_type=type(error).__name__))
                self.db.commit()
            except BaseException:
                self.db.rollback()
                raise
            raise PendingExecution("original owner intent retained; explicit readback or abandonment only") from error
        return self._finish(key, expected_protocol_digest, receipt)

    def _finish(self, key, expected_protocol_digest, receipt):
        self.owner._begin()
        try:
            row = self._bound(key, expected_protocol_digest)
            if row["final"] is not None:
                self.db.commit()
                return json.loads(row["final"])
            if row["state"] != "CLAIMED":
                raise PendingExecution("only an original claimed attempt may settle")
            part = partition(self.config, row["j"])
            original = self.db.execute("SELECT * FROM intents WHERE partition=? AND request='confirmation'",
                                       (part.digest,)).fetchone()
            if (original is None or original["status"] != "committed"
                    or json.loads(original["receipt"]) != receipt
                    or json.loads(original["payload"]) != self._payload(row)
                    or json.loads(original["identity"]) != asdict(identity(self.config_digest, row["protocol_digest"]))):
                raise ValueError("original committed CellOwner receipt required")
            spec, output = json.loads(row["protocol"]), receipt["output"]
            calls = list(self.db.execute("SELECT * FROM promotion_calls WHERE j=? ORDER BY ordinal,arm",
                                        (row["j"],)))
            expected = [(i, arm) for i in range(spec["expected_n"]) for arm in ("baseline", "candidate")]
            if ([(r["ordinal"], r["arm"]) for r in calls] != expected
                    or any(r["phase"] != "RETURNED" or r["work_units"] is None for r in calls)
                    or output["protocol_digest"] != row["protocol_digest"]
                    or output["batch_digest"] != row["batch_digest"]
                    or output["completed_rows"] != spec["expected_n"]
                    or output["verdict"] not in ("RULE_PASS", "RULE_HOLD")
                    or receipt["work_units"] != 1 + sum(r["work_units"] for r in calls)):
                raise ValueError("whole fixed batch and original costs required")
            status = output["verdict"] if receipt["status"] == "committed" else "OWNER_BUDGET_REJECTED"
            result = dict(schema="hepta.adaptive-promotion.final.v1", status=status, attempt_spent=True,
                          j=row["j"], request=key, protocol_digest=row["protocol_digest"],
                          reservation=json.loads(row["reservation"]), owner_receipt=receipt,
                          preparation_cost=spec["preparation_cost"], authority="NONE",
                          scope="fixed-batch arithmetic only; no sampler or deployment authority")
            self._event("FINALIZED_FROM_OWNER", row["j"], dict(status=status, owner_sequence=receipt["sequence"]))
            self.db.execute("UPDATE promotion_attempts SET state='FINAL',final=? WHERE j=?",
                            (canonical(result, 262144), row["j"]))
            self.db.commit()
            return result
        except BaseException:
            self.db.rollback()
            raise

    def reconcile_committed(self, key, expected_protocol_digest):
        row = self._bound(key, expected_protocol_digest)
        if row["final"] is not None:
            return json.loads(row["final"])
        part = partition(self.config, row["j"])
        retained = self.db.execute("SELECT status FROM intents WHERE partition=? AND request='confirmation'",
                                   (part.digest,)).fetchone()
        if row["state"] != "CLAIMED" or retained is None or retained["status"] != "committed":
            raise PendingExecution("no committed original outcome; no scorer or readback callback will run")
        component = ScoringComponent(self, row["j"], json.loads(row["protocol"]), None)

        def forbidden_readback(_):
            raise AssertionError("committed owner recovery must not dispatch readback")

        receipt = self.owner.reconcile(part, component, "confirmation", forbidden_readback)
        return self._finish(key, expected_protocol_digest, receipt)

    def abandon(self, key, expected_protocol_digest, reason):
        _token(reason)
        self.owner._begin()
        try:
            row = self._bound(key, expected_protocol_digest)
            if row["final"] is not None:
                self.db.commit()
                return json.loads(row["final"])
            original = self.db.execute("SELECT status,receipt FROM intents WHERE partition=? AND request='confirmation'",
                                       (partition(self.config, row["j"]).digest,)).fetchone()
            result = dict(schema="hepta.adaptive-promotion.abandon.v1", status="ABANDONED_SPENT",
                          j=row["j"], protocol_digest=row["protocol_digest"], reason=reason,
                          attempt_spent=True, prior_state=row["state"],
                          owner_status=original["status"] if original else None,
                          owner_receipt=json.loads(original["receipt"]) if original and original["receipt"] else None,
                          preparation_cost=json.loads(row["protocol"])["preparation_cost"],
                          authority="NONE", costs="all known/unknown arm observations retained")
            self._event("ABANDONED_SPENT", row["j"], result)
            self.db.execute("UPDATE promotion_attempts SET state='ABANDONED',final=? WHERE j=?",
                            (canonical(result, 262144), row["j"]))
            self.db.commit()
            return result
        except BaseException:
            self.db.rollback()
            raise

    def _call_start(self, j, ordinal, arm, sample):
        self.owner._begin()
        try:
            row = self.db.execute("SELECT state FROM promotion_attempts WHERE j=?", (j,)).fetchone()
            if row is None or row["state"] != "CLAIMED":
                raise PendingExecution("attempt is no longer dispatchable")
            event = self._event("ARM_STARTED", j, dict(ordinal=ordinal, arm=arm,
                                                       receipt_id=sample["receipt_id"], unit_id=sample["unit_id"]))
            self.db.execute("INSERT INTO promotion_calls VALUES(?,?,?,'STARTED',?,NULL,NULL,NULL,NULL,?)",
                            (j, ordinal, arm, event, os.getpid()))
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def _call_finish(self, j, ordinal, arm, phase, raw, elapsed):
        work = raw.get("work_units") if type(raw) is dict else None
        if type(work) is not int or not 0 <= work <= 10**12:
            work = None
        encoded = canonical(raw, 16384)
        self.owner._begin()
        try:
            before = self.db.execute("SELECT phase FROM promotion_calls WHERE j=? AND ordinal=? AND arm=?",
                                     (j, ordinal, arm)).fetchone()
            if before is None or before["phase"] != "STARTED":
                raise ValueError("arm return must match its one durable dispatch")
            event = self._event("ARM_" + phase, j, dict(ordinal=ordinal, arm=arm,
                                                        elapsed_ns=elapsed, reported_work=work))
            self.db.execute("UPDATE promotion_calls SET phase=?,finish_event=?,raw=?,elapsed_ns=?,work_units=? WHERE j=? AND ordinal=? AND arm=?",
                            (phase, event, encoded, elapsed, work, j, ordinal, arm))
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise
