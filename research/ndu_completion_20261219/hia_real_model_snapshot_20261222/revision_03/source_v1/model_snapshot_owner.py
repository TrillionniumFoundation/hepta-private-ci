"""Publish and restore one complete retained model in an isolated host namespace."""
from hashlib import sha256
import json
import struct
import time
from bias_owner import F64BiasOwner, checked_edits
from checkpoint_snapshot import ROLE, SIZE, OFFSET, WIDTH, check_model
from host_backend import frozen, require
from owner_lock import serialized
from word_ledger import epoch, transaction
from owner_metadata_v2 import wire

BUDGET = {"schema": "ndu.hia.f64-word-budget.v1", "max_lifetime_call_slots": 128,
          "transaction_wall_ns": 1_330_000_000_000, "cleanup_reserve_ns": 5_000_000_000}


def no_quality_adoption(_):
    require(False, "E_MODEL_COPY_NO_QUALITY_ADOPTION")


class ModelSnapshotOwner(F64BiasOwner):
    """The SQLite head selects immutable full-model bytes, never production state."""

    def __init__(self, database, backend, pair):
        self.parent_bytes, self.candidate_bytes = pair["parent"], pair["candidate"]
        self.original = frozen(pair["original_identity"])
        self.candidate = frozen(pair["candidate_identity"])
        check_model(self.parent_bytes, self.original)
        check_model(self.candidate_bytes, self.candidate)
        require(self.parent_bytes[:OFFSET] == self.candidate_bytes[:OFFSET]
                and self.parent_bytes[OFFSET + WIDTH:] == self.candidate_bytes[OFFSET + WIDTH:],
                "E_MODEL_COPY_ONLY_BIAS")
        self.binding = {
            "schema": "ndu.hia.isolated-model-binding.v1", "selection": ROLE,
            "byte_length": SIZE, "selection_offset": OFFSET, "selection_length": WIDTH,
            "original_identity": self.original, "candidate_identity": self.candidate,
            "model_inputs": frozen(pair["model_inputs"]), "role_table_ids": frozen(pair["role_table_ids"]),
            "parent_sha256": sha256(self.parent_bytes).hexdigest(),
            "candidate_sha256": sha256(self.candidate_bytes).hexdigest(),
            "scope": "isolated retained model bytes; no model forward or production adoption"}
        super().__init__(database, backend, quality_validator=no_quality_adoption, cost_contract=BUDGET)

    def initialize(self, *args, **kwargs):
        require(False, "E_MODEL_COPY_USE_INITIALIZE_MODEL")

    def stage(self, *args, **kwargs):
        require(False, "E_MODEL_COPY_USE_STAGE_MODEL")

    def decide(self, *args, **kwargs):
        require(False, "E_MODEL_COPY_NO_QUALITY_ADOPTION")

    def _model(self, artifact, candidate):
        raw = self.read(artifact)
        expected = self.candidate_bytes if candidate else self.parent_bytes
        check_model(raw, self.candidate if candidate else self.original)
        require(raw == expected, "E_MODEL_COPY_COMPLETE_BYTES")
        return raw

    def _binding(self, head):
        require(wire(head.get("model_binding")) == wire(self.binding)
                and head.get("byte_length") == SIZE, "E_MODEL_COPY_BINDING")

    @serialized
    def initialize_model(self, artifact):
        artifact = frozen(artifact)
        self._model(artifact, False)
        head = dict(generation=0, epoch=0, artifact=artifact, byte_length=SIZE,
                    model_binding=self.binding, state="ready", reservation=None,
                    pending_stage=None, candidate_artifact=None)
        with transaction(self.db):
            require(not self.db.execute("SELECT 1 FROM head").fetchone(), "E_F64_EXISTS")
            self.db.execute("INSERT INTO head VALUES(1,?)", (self._json(head),))
            self.db.execute("INSERT INTO versions VALUES(0,?)", (self._json(head),))
        return frozen(head)

    @serialized
    def stage_model(self, key, expected):
        started, boot = time.monotonic_ns(), epoch()
        expected, lease = frozen([expected, self.backend.lease])
        old = struct.unpack("<64Q", self.parent_bytes[OFFSET:OFFSET + WIDTH])
        new = struct.unpack("<64Q", self.candidate_bytes[OFFSET:OFFSET + WIDTH])
        edits = [[i, a, b] for i, (a, b) in enumerate(zip(old, new))]
        request = dict(action="ndu-isolated-model-stage-v1", expected=expected,
                       lease=lease, edits=edits, binding=self.binding)
        replay = self._replay(key, request)
        if replay is not None:
            return replay
        self._binding(expected)
        before = self._model(expected["artifact"], False)
        require(checked_edits(before[OFFSET:OFFSET + WIDTH], edits)
                == self.candidate_bytes[OFFSET:OFFSET + WIDTH], "E_MODEL_COPY_EXPECTED_EDITS")
        cap = self.backend.inspect()
        require(cap == 10000, "E_MODEL_COPY_RETAINED_CAP")
        replay = self._begin(key, request, expected, "ready")
        if replay is not None:
            return replay
        try:
            self.ledger.reserve(key, expected, lease, 64, cap, started, boot)
            changed = self._apply(key, "forward", before[OFFSET:OFFSET + WIDTH], edits, lease)
            candidate = before[:OFFSET] + changed + before[OFFSET + WIDTH:]
            check_model(candidate, self.candidate)
            require(candidate == self.candidate_bytes, "E_MODEL_COPY_RETAINED_CANDIDATE")
            artifact = self.backend.put(candidate, "ndu-isolated-complete-model", {
                "parent": expected["artifact"], "code_lease": lease,
                "request_key": key, "model_binding": self.binding, "production_applied": False})
            self._model(artifact, True)
            self.ledger.transition(key, "await_decision")
            head = {**expected, "epoch": expected["epoch"] + 1, "state": "isolated_staged",
                    "pending_stage": key, "candidate_artifact": artifact}
            result = dict(status="isolated_staged", parent=expected, code_lease=lease,
                          candidate_artifact=artifact, edits=edits,
                          active_parent_unchanged=True, production_applied=False,
                          scientific_quality_adopted=False, cost=self.ledger.report(key))
            return self._publish(key, key, expected, result, head)
        except BaseException as error:
            self._poison(key, key, error)
            raise

    def _staged(self, expected):
        self._binding(expected)
        key = expected.get("pending_stage")
        row = self.db.execute("SELECT phase,reply FROM operations WHERE request_key=?", (key,)).fetchone()
        require(row is not None and row["phase"] == "complete" and row["reply"] is not None,
                "E_MODEL_COPY_COMPLETE_STAGE")
        stage = json.loads(row["reply"])
        require(stage.get("status") == "isolated_staged"
                and wire(stage["code_lease"]) == wire(self.backend.lease)
                and wire(expected.get("candidate_artifact")) == wire(stage["candidate_artifact"]),
                "E_MODEL_COPY_STAGE_BINDING")
        self._model(stage["parent"]["artifact"], False)
        self._model(stage["candidate_artifact"], True)
        require(self.ledger.guard(key)["state"] == "await_decision", "E_MODEL_COPY_PENDING_LEDGER")
        return key, stage

    @serialized
    def commit_model_copy(self, key, expected):
        expected = frozen(expected)
        request = dict(action="ndu-isolated-model-commit-v1", expected=expected)
        replay = self._replay(key, request)
        if replay is not None:
            return replay
        stage_key, stage = self._staged(expected)
        require(wire(expected["artifact"]) == wire(stage["parent"]["artifact"]),
                "E_MODEL_COPY_PARENT_ACTIVE")
        replay = self._begin(key, request, expected, "isolated_staged")
        if replay is not None:
            return replay
        try:
            self._model(stage["candidate_artifact"], True)
            head = {**expected, "generation": expected["generation"] + 1,
                    "epoch": expected["epoch"] + 1, "artifact": stage["candidate_artifact"],
                    "state": "isolated_committed", "reservation": None}
            result = dict(status="isolated_model_copy_committed", code_lease=stage["code_lease"],
                          complete_candidate_verified=True, model_calls=0,
                          production_applied=False, scientific_quality_adopted=False,
                          cost=self.ledger.report(stage_key))
            return self._publish(key, stage_key, expected, result, head)
        except BaseException as error:
            self._poison(key, stage_key, error)
            raise

    @serialized
    def restore_model_copy(self, key, expected):
        expected = frozen(expected)
        request = dict(action="ndu-isolated-model-restore-v1", expected=expected)
        replay = self._replay(key, request)
        if replay is not None:
            return replay
        stage_key, stage = self._staged(expected)
        require(wire(expected["artifact"]) == wire(stage["candidate_artifact"]),
                "E_MODEL_COPY_CANDIDATE_ACTIVE")
        replay = self._begin(key, request, expected, "isolated_committed")
        if replay is not None:
            return replay
        try:
            before = self._model(expected["artifact"], True)
            self.ledger.transition(stage_key, "inverse")
            inverse = [[i, new, old] for i, old, new in stage["edits"]]
            bias = self._apply(stage_key, "inverse", before[OFFSET:OFFSET + WIDTH],
                               inverse, stage["code_lease"])
            restored = before[:OFFSET] + bias + before[OFFSET + WIDTH:]
            check_model(restored, self.original)
            require(restored == self.parent_bytes
                    == self.read(stage["parent"]["artifact"]), "E_MODEL_COPY_WHOLE_RESTORED")
            artifact = self.backend.put(restored, "ndu-isolated-restored-model", {
                "parent": stage["parent"]["artifact"], "candidate": stage["candidate_artifact"],
                "request_key": key, "code_lease": stage["code_lease"],
                "production_applied": False})
            self._model(artifact, False)
            self.ledger.transition(stage_key, "complete")
            head = {**expected, "generation": expected["generation"] + 1,
                    "epoch": expected["epoch"] + 1, "artifact": artifact, "state": "ready",
                    "reservation": None, "pending_stage": None, "candidate_artifact": None}
            result = dict(status="isolated_complete_parent_restored",
                          complete_parent_restored=True, full_model_bytes=SIZE, verified_roles=21,
                          restored_artifact=artifact, code_lease=stage["code_lease"],
                          model_calls=0, production_applied=False, scientific_quality_adopted=False,
                          cost=self.ledger.report(stage_key))
            return self._publish(key, stage_key, expected, result, head)
        except BaseException as error:
            self._poison(key, stage_key, error)
            raise
