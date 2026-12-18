"""Version-bound pure inference using the original owner's intent/readback path."""

from dataclasses import asdict
import json

from hepta_cells.component_types import (
    CellError, Partition, PendingExecution, RequestConflict,
    _bounded_json, _hex, _token, digest,
)


class JointConsumerMixin:
    """One durable consumer lease per group; unknown steps require host readback."""

    def consume(self, group_id, consumer_id, expected_snapshot, steps, *, finalizer=None, finalizer_digest=None):
        return self._consume(group_id, consumer_id, expected_snapshot, steps, finalizer, finalizer_digest, resume=False)

    def resume_consumer(self, group_id, consumer_id, expected_snapshot, steps, *, finalizer=None, finalizer_digest=None):
        return self._consume(group_id, consumer_id, expected_snapshot, steps, finalizer, finalizer_digest, resume=True)

    def consumer_receipt(self, consumer_id):
        """Return only the recorded outcome, without resuming or issuing work."""
        _token(consumer_id)
        row = self.db.execute("SELECT receipt FROM joint_consumers WHERE consumer_id=?", (consumer_id,)).fetchone()
        return json.loads(row["receipt"]) if row and row["receipt"] else None

    def _consume(self, group_id, consumer_id, expected_snapshot, steps, finalizer, finalizer_digest, *, resume):
        _token(group_id)
        _token(consumer_id)
        source = json.loads(_bounded_json(expected_snapshot))
        work = tuple(steps)
        if not 1 <= len(work) <= 64:
            raise CellError("joint consumer requires one to 64 explicit steps")
        if (finalizer is None) != (finalizer_digest is None):
            raise CellError("finalizer must bind its exact host implementation digest")
        if finalizer_digest is not None:
            _hex(finalizer_digest)
        members = {m["partition"]["cell_id"]: m for m in source["members"]}
        descriptions, execution = [], []
        for part, component, request_id, payload in work:
            if type(part) is not Partition:
                raise CellError("consumer needs canonical partitions")
            _token(request_id)
            identity = self._identity(component)
            member = members.get(part.cell_id)
            if member is None or asdict(identity) != member["identity"]:
                raise CellError("consumer component differs from the accepted group")
            if identity.effectful:
                raise CellError("joint consumer supports pure inference only")
            if (part.principal_id, part.agent_id) != (member["partition"]["principal_id"], member["partition"]["agent_id"]):
                raise CellError("consumer changed its owner scope")
            frozen = json.loads(_bounded_json(payload))
            descriptions.append({"partition": asdict(part), "identity": asdict(identity), "request_id": request_id, "payload": frozen})
            execution.append((part, component, request_id, frozen))
        if len({(x["partition"]["cell_id"], x["partition"]["run_id"], x["request_id"]) for x in descriptions}) != len(descriptions):
            raise CellError("consumer step IDs must be unique")
        request = {"group_id": group_id, "source_snapshot": source, "steps": descriptions, "finalizer_digest": finalizer_digest}
        request_digest = digest(request)
        self._begin()
        try:
            prior = self.db.execute("SELECT * FROM joint_consumers WHERE consumer_id=?", (consumer_id,)).fetchone()
            if prior:
                if prior["request_digest"] != request_digest:
                    raise RequestConflict("consumer ID is already bound to another request")
                if prior["status"] == "committed":
                    self.db.commit()
                    return json.loads(prior["receipt"])
                if prior["status"] == "aborted":
                    raise CellError("consumer was explicitly aborted")
                if not resume:
                    raise PendingExecution("consumer is pending; use explicit resume after inspecting original intents")
            elif resume:
                raise CellError("cannot resume an unknown consumer")
            if self._snapshot(group_id) != source:
                raise CellError("consumer snapshot is no longer the accepted group")
            generations = {}
            for part, component, request_id, payload in execution:
                self._population.describe(part, component)
                cell = self._cell(part)
                member = members[part.cell_id]
                epoch = self.db.execute("SELECT epoch FROM population_partitions WHERE partition=?", (part.digest,)).fetchone()
                if cell["identity"] != _bounded_json(member["identity"]) or epoch is None or epoch["epoch"] != member["logical_epoch"]:
                    raise CellError("consumer partition is stale")
                generations[part.digest] = cell["generation"]
                if not prior and self.db.execute("SELECT 1 FROM intents WHERE partition=? AND request=?", (part.digest, request_id)).fetchone():
                    raise RequestConflict("new consumer cannot claim a pre-existing operation")
            if not prior:
                if self._pending_dependencies(group_id):
                    raise PendingExecution("an existing original dependency operation must settle before acquiring the group")
                if self.db.execute("SELECT 1 FROM joint_consumers WHERE group_id=? AND status='pending'", (group_id,)).fetchone():
                    raise PendingExecution("another consumer holds this group")
                if self.db.execute("SELECT count(*) FROM joint_consumers").fetchone()[0] >= self.limits.max_intents:
                    raise CellError("joint consumer capacity exhausted")
                stored = {"request": request, "partition_generations": generations}
                self.db.execute("INSERT INTO joint_consumers VALUES(?,?,?,?,'pending',NULL)", (consumer_id, group_id, request_digest, _bounded_json(stored)))
            else:
                stored = json.loads(prior["request"])
                if generations != stored["partition_generations"]:
                    raise CellError("consumer partition generation changed during interruption")
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise
        receipts = []
        self._active_consumer = (consumer_id, request_digest)
        try:
            for part, component, request_id, payload in execution:
                result = super().step(part, component, request_id, payload)
                if result["status"] != "committed" or result["state_applied"] is not True or result["epoch"] != generations[part.digest] or result["identity_digest"] != self._identity(component).digest or result["population"]["logical_epoch"] != members[part.cell_id]["logical_epoch"]:
                    raise CellError("consumer step did not produce an applied receipt for the accepted version")
                receipts.append(result)
        finally:
            self._active_consumer = None
        self._begin()
        try:
            saved = self.db.execute("SELECT * FROM joint_consumers WHERE consumer_id=?", (consumer_id,)).fetchone()
            if saved and saved["status"] == "committed" and saved["request_digest"] == request_digest:
                self.db.commit()
                return json.loads(saved["receipt"])
            if saved is None or saved["status"] != "pending" or saved["request_digest"] != request_digest or self._snapshot(group_id) != source:
                raise CellError("consumer changed before finalization")
            state_receipt = finalizer(self.db, json.loads(_bounded_json(source)), request_digest, json.loads(_bounded_json(receipts))) if finalizer else None
            if not self.db.in_transaction:
                raise CellError("trusted finalizer violated the transaction-neutral contract")
            receipt = {"schema": "hepta.joint-consumer-receipt.v1", "consumer_id": consumer_id, "request_digest": request_digest, "accepted_snapshot": source, "step_receipts": receipts, "state_receipt": state_receipt, "status": "committed"}
            encoded = _bounded_json(receipt)
            self.db.execute("UPDATE joint_consumers SET status='committed',receipt=? WHERE consumer_id=? AND status='pending'", (encoded, consumer_id))
            self.db.commit()
            return json.loads(encoded)
        except BaseException:
            self.db.rollback()
            raise

    def abort_consumer(self, consumer_id, expected_request_digest, reason):
        """Record known partial results; never clear an unknown original intent."""
        _token(consumer_id)
        _hex(expected_request_digest)
        if type(reason) is not str or not 1 <= len(reason) <= 1024:
            raise CellError("explicit bounded abort reason required")
        self._begin()
        try:
            saved = self.db.execute("SELECT * FROM joint_consumers WHERE consumer_id=?", (consumer_id,)).fetchone()
            if saved is None or saved["request_digest"] != expected_request_digest:
                raise RequestConflict("abort does not bind the retained consumer")
            if saved["status"] != "pending":
                self.db.commit()
                return json.loads(saved["receipt"])
            request = json.loads(saved["request"])["request"]
            known = []
            for step in request["steps"]:
                part = Partition(**step["partition"])
                row = self.db.execute("SELECT status,receipt FROM intents WHERE partition=? AND request=?", (part.digest, step["request_id"])).fetchone()
                if row and row["status"] != "committed":
                    raise PendingExecution("original operation outcome is unknown; host readback remains required")
                if row:
                    original = json.loads(row["receipt"])
                    known.append({"partition_digest": part.digest, "request_id": step["request_id"], "receipt_digest": digest(original), "identity_digest": original["identity_digest"], "status": original["status"]})
                else:
                    known.append(None)
            receipt = {"schema": "hepta.joint-consumer-abort.v2", "consumer_id": consumer_id, "request_digest": expected_request_digest, "reason": reason, "known_step_receipts": known, "status": "aborted"}
            encoded = _bounded_json(receipt)
            self.db.execute("UPDATE joint_consumers SET status='aborted',receipt=? WHERE consumer_id=?", (encoded, consumer_id))
            self.db.commit()
            return json.loads(encoded)
        except BaseException:
            self.db.rollback()
            raise
