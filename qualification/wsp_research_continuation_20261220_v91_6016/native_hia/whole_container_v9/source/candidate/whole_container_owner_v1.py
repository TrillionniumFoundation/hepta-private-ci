# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""One durable whole-safetensors transaction above the unchanged HIA page kernel.

Only an isolated, new owner is admitted. A stage never changes the active parent;
the only decision in this version is an explicit unqualified whole-object inverse.
No acceptance, production pointer, new parameter node, or numeric BA proof exists.
"""
import json
import os
from pathlib import Path
import stat
import time

from owner_metadata_v2 import OwnerRejected, wire
from cost_owner import CostedF32Owner, _CostRawOwner, freeze
from f32_page import PAGE_WORDS
from safetensors_scope_v1 import (SCHEMA, WORDS, admit_write_set, digest, require,
                                  validate_layout, validate_scope)

STAGE_ACTION = "f32-safetensors-complete-stage-v1"
INVERSE_ACTION = "f32-safetensors-unqualified-inverse-v1"
DECISION_SCHEMA = "hepta.wsp.whole-container-unqualified-decision.v1"


def stage_request(expected, lease, edits, digest_value, mode):
    return {"action": STAGE_ACTION, "expected": expected, "lease": lease,
            "edits": edits, "candidate_sha256": digest_value, "mode": mode}


def inverse_request(expected, decision_artifact):
    return {"action": INVERSE_ACTION, "expected": expected, "decision_artifact": decision_artifact}


def initial_binding(scope):
    return {"schema": SCHEMA, "container_contract": scope,
            "container_contract_id": digest(wire(scope)), "dtype": "f32le",
            "shape": scope["shape"], "tensor_name": scope["tensor_name"],
            "initial_sha256": scope["parent_sha256"],
            "inference_representation": "existing_safetensors_factor_storage",
            "inference_equivalence_attested": False,
            "storage_factor": {"policy": "exact_f32_storage_only", "word_count": WORDS},
            "effective_parent": {"evaluated": False, "admitted": False},
            "behavior": {"evaluated": False, "quality_qualified": False}}


class _ContainerRawOwner(_CostRawOwner):
    def __init__(self, database, backend, *, quality_validator, scope):
        self.scope = scope
        super().__init__(database, backend, quality_validator=quality_validator)

    def initialize(self, artifact, tensor_binding):
        artifact, binding = freeze([artifact, tensor_binding])
        expected_binding = initial_binding(self.scope)
        expected_binding.update(transaction_cost_contract=self.cost_owner.policy,
                                transaction_cost_contract_id=self.cost_owner.contract_id)
        require(wire(binding) == wire(expected_binding), "E_WSP_CONTAINER_SCOPE",
                "owner-generated complete container binding required")
        data = self.read(artifact)
        validate_layout(data, self.scope, "parent_sha256")
        head = {"generation": 0, "epoch": 0, "artifact": artifact,
                "byte_length": len(data), "tensor_binding": binding,
                "state": "ready", "reservation": None, "pending_stage": None,
                "candidate_artifact": None}
        self.db.execute("BEGIN IMMEDIATE")
        try:
            require(not self.db.execute("SELECT 1 FROM head").fetchone(),
                    "E_WSP_EXISTS", "whole-container owner already initialized")
            self.db.execute("INSERT INTO head VALUES(1,?)", (self._json(head),))
            self.db.execute("INSERT INTO versions VALUES(0,?)", (self._json(head),))
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        return head

    def _apply(self, mode, lease, before, edits):
        require(mode == "buffer", "E_WSP_MODE", "whole-container contract uses the existing buffer page ABI")
        inverse = digest(before) == self.scope["candidate_sha256"]
        exact, gate, layout = admit_write_set(before, edits, self.scope, inverse=inverse)
        pages = self._plan(edits, WORDS)
        require([page for page, _ in pages] == [0, 1, 2],
                "E_WSP_CONTAINER_WRITE_SET", "three pages belong to one complete write set")
        candidate = bytearray(before)
        receipts = []
        for page, local in pages:
            start = layout["target_start"] + page * PAGE_WORDS * 4
            end = start + PAGE_WORDS * 4
            output, receipt = self._page(mode, lease, before[start:end], local)
            candidate[start:end] = output
            receipts.append({"page": page, "container_start": start, "container_end": end,
                             "word_count": PAGE_WORDS, "edit_count": len(local), "invocation": receipt})
        candidate = bytes(candidate)
        require(candidate == exact, "E_WSP_CONTAINER_RESULT", "native pages differ from the whole frozen object")
        return candidate, receipts, gate

    def stage(self, key, expected, lease, edits, *, candidate_sha256, mode):
        expected, lease, edits, wanted, mode = freeze([expected, lease, edits, candidate_sha256, mode])
        request = stage_request(expected, lease, edits, wanted, mode)
        require(key == self.scope["stage_request_key"]
                and wanted == self.scope["candidate_sha256"] and mode == "buffer",
                "E_WSP_CONTAINER_SCOPE", "complete candidate or mode differs")
        replay = self._begin(key, request, expected, "ready")
        if replay is not None:
            return replay
        try:
            before = self.read(expected["artifact"])
            candidate, receipts, gate = self._apply(mode, lease, before, edits)
            artifact = self.backend.put(candidate, "wsp-safetensors-complete-candidate", {
                "parent": expected["artifact"], "code_lease": lease, "request_key": key,
                "container_contract_id": digest(wire(self.scope)),
                "write_set_sha256": self.scope["write_set_sha256"], "storage_gate": gate})
            require(self.read(artifact) == candidate, "E_WSP_CONTAINER_RESULT", "retained candidate changed")
            head = {**expected, "epoch": expected["epoch"] + 1, "state": "quality_pending",
                    "pending_stage": key, "candidate_artifact": artifact}
            return self._finish(key, expected, {
                "status": "staged", "parent": expected, "code_lease": lease, "mode": mode,
                "edits": edits, "pages": receipts, "candidate_artifact": artifact,
                "storage_gate": gate, "active_parent_unchanged": True,
                "effective_parent_evaluated": False, "model_quality_admitted": False,
                "production_applied": False}, head)
        except OwnerRejected as exc:
            return self._finish(key, expected, {"status": "rejected", "code": exc.code, "message": str(exc)})
        except BaseException:
            self._unknown(key)
            raise

    def decide(self, *_args, **_kwargs):
        raise OwnerRejected("E_WSP_CONTAINER_NO_ACCEPT", "this owner has only an explicit unqualified inverse")

    def reject_unqualified(self, key, expected, decision_artifact):
        expected, decision_artifact = freeze([expected, decision_artifact])
        require(key == self.scope["inverse_request_key"], "E_WSP_CONTAINER_SCOPE",
                "the original inverse key is part of this immutable transaction scope")
        request = inverse_request(expected, decision_artifact)
        replay = self._replay(key, request)
        if replay is not None:
            return replay
        decision = freeze(self.quality_validator(self.read(decision_artifact)))
        wanted = {"schema": DECISION_SCHEMA,
                  "container_contract_id": digest(wire(self.scope)),
                  "parent_sha256": self.scope["parent_sha256"],
                  "candidate_sha256": self.scope["candidate_sha256"],
                  "write_set_sha256": self.scope["write_set_sha256"],
                  "planning_evidence_sha256": self.scope["planning_evidence_sha256"],
                  "accepted": False, "evaluation_complete": False,
                  "reason": "NO_SCIENTIFIC_QUALITY_ACCEPTANCE", "production_applied": False}
        require(wire(decision) == wire(wanted), "E_WSP_CONTAINER_DECISION",
                "exact unqualified rejection required; no completed evaluation may be invented")
        row = self.db.execute("SELECT phase,reply FROM operations WHERE request_key=?",
                              (expected.get("pending_stage"),)).fetchone()
        require(row is not None and row["phase"] == "complete" and row["reply"] is not None,
                "E_WSP_STAGE", "original complete stage provenance required")
        stage = json.loads(row["reply"])
        parent = stage["parent"]
        require(stage["status"] == "staged" and wire(stage["head"]) == wire(expected)
                and wire(expected["artifact"]) == wire(parent["artifact"])
                and wire(expected["candidate_artifact"]) == wire(stage["candidate_artifact"]),
                "E_WSP_CONTAINER_DECISION", "decision must bind the entire original pending stage")
        replay = self._begin(key, request, expected, "quality_pending")
        if replay is not None:
            return replay
        try:
            candidate = self.read(stage["candidate_artifact"])
            inverse = [[i, new, old] for i, old, new in stage["edits"]]
            restored, receipts, gate = self._apply(stage["mode"], stage["code_lease"], candidate, inverse)
            require(restored == self.read(parent["artifact"]), "E_WSP_CONTAINER_INVERSE",
                    "complete parent byte equality is required")
            artifact = self.backend.put(restored, "wsp-safetensors-complete-inverse", {
                "parent": parent["artifact"], "candidate": stage["candidate_artifact"],
                "stage_key": expected["pending_stage"], "request_key": key,
                "container_contract_id": digest(wire(self.scope)), "full_inverse": True})
            require(self.read(artifact) == restored, "E_WSP_CONTAINER_INVERSE", "retained inverse changed")
            head = {**expected, "epoch": expected["epoch"] + 1, "state": "ready",
                    "reservation": None, "pending_stage": None, "candidate_artifact": None}
            return self._finish(key, expected, {
                "status": "unqualified_candidate_restored", "decision_artifact": decision_artifact,
                "inverse_artifact": artifact, "pages": receipts, "storage_gate": gate,
                "complete_parent_restored": True, "generation_unchanged": True,
                "active_parent_unchanged": True, "model_quality_admitted": False,
                "effective_parent_evaluated": False, "production_applied": False,
                "inference_equivalence_attested": False}, head)
        except BaseException:
            self._unknown(key)
            raise


class WholeContainerCostOwner(CostedF32Owner):
    """New namespace only; no existing owner/unknown reservation is adopted.

    Normal execution is one main-thread stage and its full inverse using one
    persisted cost transaction. A pre-existing database is refused before open.
    Read original durable evidence separately; construction is never recovery.
    """
    def __init__(self, database, backend, *, quality_validator, cost_contract, container_scope):
        self.scope = validate_scope(container_scope)
        path = Path(database)
        require(path.is_absolute() and path.parent.is_dir() and not path.parent.is_symlink(),
                "E_WSP_CONTAINER_NAMESPACE", "explicit existing isolated parent directory required")
        parent_stat = path.parent.stat()
        require(parent_stat.st_uid == os.getuid() and stat.S_IMODE(parent_stat.st_mode) == 0o700,
                "E_WSP_CONTAINER_NAMESPACE", "owner directory must be owned and mode 0700")
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except OSError as exc:
            raise OwnerRejected("E_WSP_CONTAINER_NAMESPACE", "new owner file required; retained owners are not replayed") from exc
        os.close(fd)
        super().__init__(path, backend, quality_validator=quality_validator, cost_contract=cost_contract)
        self.db.execute("CREATE TABLE container_meta(id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL)")
        self.db.execute("INSERT INTO container_meta VALUES(1,?)", (wire(self.scope).decode(),))

    def _make_raw_owner(self, database, backend, *, quality_validator):
        return _ContainerRawOwner(database, backend, quality_validator=quality_validator, scope=self.scope)

    def _planning_word_count(self, expected):
        require(wire(expected.get("tensor_binding", {}).get("container_contract")) == wire(self.scope),
                "E_WSP_CONTAINER_SCOPE", "complete expected head does not bind this container contract")
        return WORDS

    def initialize(self, artifact):
        return super().initialize(artifact, initial_binding(self.scope))

    def stage(self, key, expected, lease, edits, *, candidate_sha256, mode="buffer"):
        self._entry_cpu_ns = time.process_time_ns()
        expected, lease, edits, wanted, mode = freeze([expected, lease, edits, candidate_sha256, mode])
        request = stage_request(expected, lease, edits, wanted, mode)
        require(key == self.scope["stage_request_key"], "E_WSP_CONTAINER_SCOPE",
                "a fresh key cannot reset this complete write-set transaction")
        replay = self.raw._replay(key, request)
        if replay is not None:
            return replay
        self._cost_replay(key, request)
        require(wanted == self.scope["candidate_sha256"] and mode == "buffer",
                "E_WSP_CONTAINER_SCOPE", "one full frozen buffer transaction required")
        admit_write_set(self.read(expected["artifact"]), edits, self.scope)
        plan = self._plan(expected, edits, mode)
        self._start(key, key, request, expected, kind="forward", plan=plan, lease=lease, mode=mode)
        result, error = None, None
        try:
            with self._watchdog():
                result = self.raw.stage(key, expected, lease, edits, candidate_sha256=wanted, mode=mode)
            return result
        except BaseException as exc:
            error = exc
            raise
        finally:
            self._finish_phase(result, error)

    def decide(self, *_args, **_kwargs):
        raise OwnerRejected("E_WSP_CONTAINER_NO_ACCEPT", "only reject_unqualified is available")

    def reject_unqualified(self, key, expected, decision_artifact):
        self._entry_cpu_ns = time.process_time_ns()
        expected, decision_artifact = freeze([expected, decision_artifact])
        require(key == self.scope["inverse_request_key"], "E_WSP_CONTAINER_SCOPE",
                "the original inverse key is part of this immutable transaction scope")
        request = inverse_request(expected, decision_artifact)
        replay = self.raw._replay(key, request)
        if replay is not None:
            return replay
        self._cost_replay(key, request)
        self._planning_word_count(expected)
        self._start(expected.get("pending_stage"), key, request, expected, kind="inverse_or_quality")
        result, error = None, None
        try:
            with self._watchdog():
                result = self.raw.reject_unqualified(key, expected, decision_artifact)
            return result
        except BaseException as exc:
            error = exc
            raise
        finally:
            self._finish_phase(result, error)
