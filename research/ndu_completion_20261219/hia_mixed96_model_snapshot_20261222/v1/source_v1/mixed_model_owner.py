"""A 96-word proposal batch over two regions of an immutable complete model copy."""
from hashlib import sha256
import os
import struct
import time
from host_backend import finite_word, frozen, require
from owner_metadata_v2 import SnapshotOwner, wire
from owner_lock import open_lock, serialized
from word_ledger import epoch
from model_snapshot_owner import ModelSnapshotOwner, no_quality_adoption
from mixed_word_ledger import MixedWordLedger
from mixed_snapshot import SIZE, WIDTH, WORDS, SELECTIONS, check_model, selected, scatter


def words(data):
    require(type(data) is bytes and len(data) == WIDTH, "E_MIXED96_WORDS")
    values = struct.unpack("<96Q", data)
    require(all(finite_word(v) for v in values), "E_F64_NONFINITE")
    return values


def checked_edits(data, edits):
    before, result = words(data), list(words(data))
    require(type(edits) is list and len(edits) == WORDS, "E_MIXED96_EDIT_COUNT")
    for expected_index, row in enumerate(edits):
        require(type(row) is list and len(row) == 3 and all(type(v) is int for v in row),
                "E_F64_EDIT_WORDS")
        index, old, new = row
        require(index == expected_index and finite_word(old) and finite_word(new)
                and before[index] == old, "E_MIXED96_EXACT_WORD_SLOT")
        result[index] = new
    return struct.pack("<96Q", *result)


class MixedModelSnapshotOwner(ModelSnapshotOwner):
    """No change to the Native ABI or original 64-word owner; whole-head host locking."""

    def __init__(self, database, backend, pair):
        self.parent_bytes, self.candidate_bytes = pair["parent"], pair["candidate"]
        self.original = frozen(pair["original_identity"])
        self.candidate = frozen(pair["candidate_identity"])
        check_model(self.parent_bytes, self.original)
        check_model(self.candidate_bytes, self.candidate)
        require(pair["selections"] == [list(s) for s in SELECTIONS]
                and pair["word_slots"] == WORDS
                and scatter(self.parent_bytes, selected(self.candidate_bytes)) == self.candidate_bytes,
                "E_MIXED96_ONLY_TWO_SELECTIONS")
        self.binding = {
            "schema": "ndu.hia.isolated-mixed96-model-binding.v1",
            "selections": [list(s) for s in SELECTIONS], "word_slots": WORDS,
            "selection_length": WIDTH, "byte_length": SIZE,
            "changed_words_by_selection": frozen(pair["changed_words_by_selection"]),
            "original_identity": self.original, "candidate_identity": self.candidate,
            "model_inputs": frozen(pair["model_inputs"]), "role_table_ids": frozen(pair["role_table_ids"]),
            "parent_sha256": sha256(self.parent_bytes).hexdigest(),
            "candidate_sha256": sha256(self.candidate_bytes).hexdigest(),
            "scope": "isolated retained model bytes; no model forward or production adoption"}
        self._method_active = False
        self._lock_fd = open_lock(database)
        try:
            SnapshotOwner.__init__(self, database, backend, quality_validator=no_quality_adoption)
            self.ledger = MixedWordLedger(self.db)
        except BaseException:
            if hasattr(self, "db"):
                self.db.close()
            os.close(self._lock_fd)
            raise

    def _apply(self, stage, direction, data, edits, lease):
        expected = checked_edits(data, edits)
        original, result = words(data), list(words(data))
        require(wire(lease) == wire(self.backend.lease), "E_F64_HELD_LEASE")
        for index, old, new in edits:
            args = (old, original[index], new)
            sequence = self.ledger.before_call(stage, direction, lease, index, args)
            value, receipt = self.backend.invoke_word(
                *args, observe=lambda receipt: self.ledger.observation(stage, sequence, receipt))
            self.ledger.after_call(stage, sequence, receipt)
            require(finite_word(value) and value == new, "E_F64_WORD_PROPOSAL_REJECTED")
            result[index] = value
        returned = struct.pack("<96Q", *result)
        require(returned == expected, "E_MIXED96_FULL_BATCH_EQUALITY")
        self.ledger.guard(stage)
        return returned

    @serialized
    def stage_model(self, key, expected):
        started, boot = time.monotonic_ns(), epoch()
        expected, lease = frozen([expected, self.backend.lease])
        old = words(selected(self.parent_bytes))
        new = words(selected(self.candidate_bytes))
        edits = [[i, a, b] for i, (a, b) in enumerate(zip(old, new))]
        request = dict(action="ndu-isolated-mixed96-model-stage-v1", expected=expected,
                       lease=lease, edits=edits, binding=self.binding)
        replay = self._replay(key, request)
        if replay is not None:
            return replay
        self._binding(expected)
        before = self._model(expected["artifact"], False)
        require(checked_edits(selected(before), edits)
                == selected(self.candidate_bytes), "E_MODEL_COPY_EXPECTED_EDITS")
        cap = self.backend.inspect()
        require(cap == 10000, "E_MODEL_COPY_RETAINED_CAP")
        replay = self._begin(key, request, expected, "ready")
        if replay is not None:
            return replay
        try:
            self.ledger.reserve(key, expected, lease, WORDS, cap, started, boot)
            changed = self._apply(key, "forward", selected(before), edits, lease)
            candidate = scatter(before, changed)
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

    @serialized
    def restore_model_copy(self, key, expected):
        expected = frozen(expected)
        request = dict(action="ndu-isolated-mixed96-model-restore-v1", expected=expected)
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
            bias = self._apply(stage_key, "inverse", selected(before),
                               inverse, stage["code_lease"])
            restored = scatter(before, bias)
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
