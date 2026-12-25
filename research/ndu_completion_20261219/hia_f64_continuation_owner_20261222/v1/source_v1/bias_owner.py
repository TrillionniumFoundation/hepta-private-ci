# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""One 64-word host snapshot; native calls produce words, never mutate a model."""
from hashlib import sha256
import json
import os
import struct
import time
from owner_metadata_v2 import SnapshotOwner, wire
from host_backend import digest, finite_word, frozen, require
from word_ledger import WordLedger, epoch, transaction
from owner_lock import open_lock, serialized

TENSOR = "parameter::theta.image_refiner__2__bias"
GATES = {"root_net_CE_strict_increase", "mean_quality_nondecrease",
         "mean_pixel_error_nonincrease", "actual_reference_Armijo_quarter",
         "mean_path_MAC_nonincrease"}
BINDINGS = {"schema", "tensor_name", "dtype", "shape", "model_identity_sha256",
            "unchanged_roles_sha256", "continuation_sha256", "quality_contract_sha256",
            "validator_source_sha256"}


def words(data):
    require(type(data) is bytes and len(data) == 512, "E_F64_64_WORDS")
    values = struct.unpack("<64Q", data)
    require(all(finite_word(v) for v in values), "E_F64_NONFINITE")
    return values


def checked_edits(data, edits):
    before = words(data)
    require(type(edits) is list and 1 <= len(edits) <= 64, "E_F64_EDIT_COUNT")
    previous, result = -1, list(before)
    for row in edits:
        require(type(row) is list and len(row) == 3 and all(type(v) is int for v in row),
                "E_F64_EDIT_WORDS")
        index, old, new = row
        require(previous < index < 64 and finite_word(old) and finite_word(new),
                "E_F64_EDIT_ORDER")
        require(before[index] == old and old != new, "E_F64_EXPECTED_WORD")
        previous, result[index] = index, new
    return struct.pack("<64Q", *result)


class F64BiasOwner(SnapshotOwner):
    """SQLite FULL/WAL and whole-head reservation supply HOST serialization.

    No hardware CAS, multi-word native atomicity, model application or lease
    adoption is implemented. Process loss leaves intent/unknown for observation.
    """
    def __init__(self, database, backend, *, quality_validator, cost_contract):
        self._method_active = False
        self._lock_fd = open_lock(database)
        try:
            super().__init__(database, backend, quality_validator=quality_validator)
            self.ledger = WordLedger(self.db, cost_contract)
        except BaseException:
            if hasattr(self, "db"):
                self.db.close()
            os.close(self._lock_fd)
            raise

    def close(self):
        require(not self._method_active, "E_F64_ACTIVE_CLOSE")
        try:
            super().close()
        finally:
            os.close(self._lock_fd)

    @serialized
    def ready_snapshot(self):
        head = self.inspect()
        require(head["state"] == "ready" and head["reservation"] is None,
                "E_F64_NOT_READY")
        return head

    @serialized
    def initialize(self, artifact, binding):
        artifact, binding = frozen([artifact, binding])
        require(type(binding) is dict and set(binding) == BINDINGS
                and binding["schema"] == "ndu.f64-bias-binding.v1"
                and binding["tensor_name"] == TENSOR and binding["dtype"] == "f64le"
                and binding["shape"] == [64] and type(binding["shape"][0]) is int,
                "E_F64_BINDING")
        require(all(digest(binding[k]) for k in BINDINGS if k.endswith("sha256")),
                "E_F64_BINDING_DIGEST")
        data = self.read(artifact)
        words(data)
        head = dict(generation=0, epoch=0, artifact=artifact, byte_length=512,
                    tensor_binding=binding, state="ready", reservation=None,
                    pending_stage=None, candidate_artifact=None)
        with transaction(self.db):
            require(not self.db.execute("SELECT 1 FROM head").fetchone(), "E_F64_EXISTS")
            self.db.execute("INSERT INTO head VALUES(1,?)", (self._json(head),))
            self.db.execute("INSERT INTO versions VALUES(0,?)", (self._json(head),))
        return head

    def _unknown(self, key):
        self.db.execute("UPDATE operations SET phase='unknown' WHERE request_key=? AND phase!='complete'",
                        (key,))

    def _poison(self, key, stage, error):
        # Persisted intent already forbids replay. If a final time check fails
        # after publication, fence that snapshot while still holding the flock.
        def fence():
            with transaction(self.db):
                row = self.db.execute("SELECT phase FROM operations WHERE request_key=?",
                                      (key,)).fetchone()
                if row is not None and row["phase"] == "complete":
                    head = self.inspect()
                    head.update(state="unknown", reservation=key)
                    self.db.execute("UPDATE head SET body=? WHERE id=1", (self._json(head),))
                    self.db.execute("UPDATE operations SET phase='unknown' WHERE request_key=?", (key,))
                else:
                    self._unknown(key)
        for action in (fence, lambda: self.ledger.unknown(stage)):
            try:
                action()
            except BaseException as failure:
                error.add_note("failure journal write: " + type(failure).__name__)

    def _publish(self, key, stage, expected, result, head):
        self.ledger.check_time(stage)
        answer = super()._finish(key, expected, result, head)
        self.ledger.check_time(stage)
        return answer

    def _apply(self, stage, direction, data, edits, lease):
        expected = checked_edits(data, edits)
        original, result = words(data), list(words(data))
        require(wire(lease) == wire(self.backend.lease), "E_F64_HELD_LEASE")
        for index, old, new in edits:
            args = (old, original[index], new)
            sequence = self.ledger.before_call(stage, direction, lease, index, args)
            value, receipt = self.backend.invoke_word(
                *args, observe=lambda receipt: self.ledger.observation(stage, sequence, receipt))
            # Even a definite native rejection remains a recorded attempt.
            self.ledger.after_call(stage, sequence, receipt)
            require(finite_word(value) and value == new, "E_F64_WORD_PROPOSAL_REJECTED")
            result[index] = value
        returned = struct.pack("<64Q", *result)
        require(returned == expected, "E_F64_FULL_BATCH_EQUALITY")
        self.ledger.guard(stage)
        return returned

    @serialized
    def stage(self, key, expected, edits, *, candidate_sha256):
        started, boot = time.monotonic_ns(), epoch()
        expected, edits, candidate_sha256 = frozen([expected, edits, candidate_sha256])
        lease = frozen(self.backend.lease)
        request = dict(action="ndu-f64-word-stage-v1", expected=expected, lease=lease,
                       edits=edits, candidate_sha256=candidate_sha256)
        replay = self._replay(key, request)
        if replay is not None:
            return replay
        require(digest(candidate_sha256), "E_F64_CANDIDATE_DIGEST")
        before = self.read(expected["artifact"])
        require(sha256(checked_edits(before, edits)).hexdigest() == candidate_sha256,
                "E_F64_DECLARED_CANDIDATE")
        cap = self.backend.inspect()
        replay = self._begin(key, request, expected, "ready")
        if replay is not None:
            return replay
        try:
            self.ledger.reserve(key, expected, lease, len(edits), cap, started, boot)
            candidate = self._apply(key, "forward", before, edits, lease)
            artifact = self.backend.put(candidate, "ndu-f64-bias-proposal", {
                "parent": expected["artifact"], "code_lease": lease, "request_key": key,
                "binding": expected["tensor_binding"], "edits_sha256": sha256(wire(edits)).hexdigest()})
            require(self.read(artifact) == candidate, "E_F64_RETAINED_CANDIDATE")
            self.ledger.transition(key, "await_decision")
            head = {**expected, "epoch": expected["epoch"] + 1, "state": "quality_pending",
                    "pending_stage": key, "candidate_artifact": artifact}
            result = dict(status="staged", parent=expected, code_lease=lease, edits=edits,
                          candidate_artifact=artifact, active_parent_unchanged=True,
                          production_applied=False, cost=self.ledger.report(key))
            self.ledger.guard(key)
            return self._publish(key, key, expected, result, head)
        except BaseException as error:
            self._poison(key, key, error)
            raise

    def _decision(self, expected, stage, decision_artifact):
        decision = frozen(self.quality_validator(self.read(decision_artifact)))
        b = expected["tensor_binding"]
        require(decision.get("schema") == "ndu.verified-bias-decision.v1"
                and decision.get("parent_sha256") == stage["parent"]["artifact"]["sha256"]
                and decision.get("candidate_sha256") == stage["candidate_artifact"]["sha256"]
                and decision.get("parent_model_sha256") == b["model_identity_sha256"]
                and decision.get("unchanged_roles_sha256") == b["unchanged_roles_sha256"]
                and decision.get("quality_contract_sha256") == b["quality_contract_sha256"]
                and decision.get("validator_source_sha256") == b["validator_source_sha256"],
                "E_F64_QUALITY_BINDING")
        require(digest(decision.get("candidate_model_sha256"))
                and digest(decision.get("candidate_continuation_sha256")),
                "E_F64_NEW_CONTEXT_BINDING")
        gates = decision.get("gates")
        require(type(gates) is dict and set(gates) == GATES
                and all(type(v) is bool for v in gates.values())
                and type(decision.get("accepted")) is bool
                and decision["accepted"] == all(gates.values()), "E_F64_ALL_FIVE_GATES")
        require(all(decision.get(k) is True for k in ("evaluation_complete", "streams_complete",
                "manifests_complete", "source_inputs_unchanged", "model_restored")),
                "E_F64_QUALITY_INCOMPLETE")
        require(all(type(decision.get(k)) is int and decision[k] == 0
                    for k in ("outer_exit_code", "child_exit_code")), "E_F64_ACTUAL_EXIT")
        require(all(type(decision.get(k)) is int and decision[k] >= 0
                    for k in ("actual_linear_calls", "actual_linear_macs")),
                "E_F64_MODEL_COST_UNKNOWN")
        return decision

    @serialized
    def decide(self, key, expected, decision_artifact):
        expected, decision_artifact = frozen([expected, decision_artifact])
        request = dict(action="ndu-f64-word-decide-v1", expected=expected,
                       decision_artifact=decision_artifact)
        replay = self._replay(key, request)
        if replay is not None:
            return replay
        stage_key = expected.get("pending_stage")
        row = self.db.execute("SELECT phase,reply FROM operations WHERE request_key=?",
                              (stage_key,)).fetchone()
        require(row is not None and row["phase"] == "complete" and row["reply"] is not None,
                "E_F64_COMPLETED_STAGE")
        stage = json.loads(row["reply"])
        require(stage["status"] == "staged"
                and wire(expected["artifact"]) == wire(stage["parent"]["artifact"])
                and wire(expected.get("candidate_artifact")) == wire(stage["candidate_artifact"])
                and wire(stage["code_lease"]) == wire(self.backend.lease), "E_F64_PENDING_PARENT")
        decision = self._decision(expected, stage, decision_artifact)
        self.ledger.guard(stage_key)
        replay = self._begin(key, request, expected, "quality_pending")
        if replay is not None:
            return replay
        try:
            candidate = self.read(stage["candidate_artifact"])
            parent = self.read(stage["parent"]["artifact"])
            require(candidate == checked_edits(parent, stage["edits"]), "E_F64_CANDIDATE_RECHECK")
            if decision["accepted"]:
                b = dict(expected["tensor_binding"])
                b.update(model_identity_sha256=decision["candidate_model_sha256"],
                         continuation_sha256=decision["candidate_continuation_sha256"])
                head = {**expected, "artifact": stage["candidate_artifact"],
                        "generation": expected["generation"] + 1, "tensor_binding": b}
                status = "quality_accepted_snapshot_only"
            else:
                self.ledger.transition(stage_key, "inverse")
                inverse = [[i, new, old] for i, old, new in stage["edits"]]
                restored = self._apply(stage_key, "inverse", candidate, inverse, stage["code_lease"])
                require(restored == parent, "E_F64_WHOLE_PARENT_RESTORED")
                head, status = dict(expected), "quality_rejected_parent_retained"
            self.ledger.transition(stage_key, "complete")
            head.update(epoch=expected["epoch"] + 1, state="ready", reservation=None,
                        pending_stage=None, candidate_artifact=None)
            result = dict(status=status, decision_artifact=decision_artifact, decision=decision,
                          complete_parent_restored=not decision["accepted"],
                          production_applied=False, cost=self.ledger.report(stage_key))
            return self._publish(key, stage_key, expected, result, head)
        except BaseException as error:
            self._poison(key, stage_key, error)
            raise
