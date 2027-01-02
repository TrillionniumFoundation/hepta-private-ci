"""Cooperative Linux, single-host research adoption with atomic receipts.

One canonical state file owns bundles, active revision and the bounded request
ledger. No production pointer, native three-action ABI or external checkpoint
is accepted. The caller owns the directory; hostile filesystem access is not
covered. A directory-fsync error after replace is an uncertain durability event
and must be reconciled with an exact retry, never a different operation.
"""
from contextlib import contextmanager
from copy import deepcopy
import fcntl
import os
from pathlib import Path
import stat
import tempfile
import time

from bundle_io import (FROZEN, canonical, digest, document, identifier, identity,
                       load_protocol, regular_bytes, require_sources, validate_bundle)
from qualification import qualify_fixture, qualify_scientific


class ResearchStore:
    def __init__(self, path):
        self.path = Path(path).absolute()
        if not self.path.is_dir() or self.path.is_symlink():
            raise ValueError("owned regular store directory required")
        self.protocol, self.protocol_sha = load_protocol()

    @contextmanager
    def locked(self):
        descriptor = os.open(self.path / "store.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            if not stat.S_ISREG(os.fstat(descriptor).st_mode):
                raise ValueError("regular cooperative lock required")
            deadline = time.monotonic() + self.protocol["lock_timeout_seconds"]
            while True:
                try:
                    fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("cooperative research lock timed out")
                    time.sleep(.01)
            try:
                yield
            finally:
                fcntl.flock(descriptor, fcntl.LOCK_UN)
        finally:
            os.close(descriptor)

    def _replace(self, state):
        raw = canonical(state)
        if len(raw) > self.protocol["maximum_state_bytes"]:
            raise ValueError("bounded state capacity exceeded")
        descriptor, name = tempfile.mkstemp(prefix="state.pending.", dir=self.path)
        # A failed pending file remains for inspection; successful replace moves
        # the same bytes to the sole authoritative state file.
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, self.path / "state.json")
        self._sync_directory()

    def _sync_directory(self):
        """Finish the directory entry's durability under the cooperative lock."""
        directory = os.open(self.path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)

    @classmethod
    def create(cls, path, store_id, *, mode="qualified_research"):
        identifier(store_id)
        if mode not in ("qualified_research", "test_only"):
            raise ValueError("explicit research mode required")
        root = Path(path).absolute()
        root.mkdir(mode=0o700, parents=True, exist_ok=False)
        store = cls(root)
        bundles = {}
        for kind, bundle_id in store.protocol["bundles"].items():
            raw = regular_bytes(FROZEN / (kind + ".bundle.json"))
            validate_bundle(raw, store.protocol)
            bundles[bundle_id] = document(raw)
        parent_id = store.protocol["bundles"]["parent_only"]
        state = dict(schema="hepta.composite-research-store.state.v1", store_id=store_id,
                     mode=mode, protocol_sha256=store.protocol_sha, revision=0,
                     baseline_bundle_id=parent_id, active_bundle_id=parent_id,
                     bundles=bundles, history=[], production_adoption=False,
                     checkpoint_import_allowed=False)
        with store.locked():
            store._validate(state)
            store._replace(state)
        return store

    def _validate(self, state):
        require_sources(self.protocol)
        if (state.get("schema") != "hepta.composite-research-store.state.v1"
                or state.get("protocol_sha256") != self.protocol_sha
                or state.get("mode") not in ("qualified_research", "test_only")
                or state.get("production_adoption") is not False
                or state.get("checkpoint_import_allowed") is not False):
            raise ValueError("store mode, source or protocol mismatch")
        identifier(state["store_id"])
        expected = set(self.protocol["bundles"].values())
        if set(state["bundles"]) != expected:
            raise ValueError("immutable bundle registry changed")
        for key, value in state["bundles"].items():
            if digest(canonical(value)) != key:
                raise ValueError("stored immutable bundle changed")
            validate_bundle(canonical(value), self.protocol)
        history = state["history"]
        if type(history) is not list or not len(history) <= self.protocol["max_history"]:
            raise ValueError("bounded request ledger exceeded")
        if type(state["revision"]) is not int or state["revision"] != len(history):
            raise ValueError("revision and atomic receipt history disagree")
        parent_id = self.protocol["bundles"]["parent_only"]
        safe_id = self.protocol["bundles"]["safe_composite"]
        if state["baseline_bundle_id"] != parent_id:
            raise ValueError("baseline parent changed")
        active, previous, operations = parent_id, None, set()
        for index, entry in enumerate(history):
            receipt = entry["receipt"]
            request = receipt["request"]
            if (digest(canonical(receipt)) != entry["receipt_sha256"]
                    or digest(canonical(request)) != receipt["request_sha256"]
                    or receipt["previous_receipt_sha256"] != previous
                    or receipt["store_id"] != state["store_id"]
                    or receipt["mode"] != state["mode"]
                    or request["store_id"] != state["store_id"]
                    or request["protocol_sha256"] != self.protocol_sha
                    or request["mode"] != state["mode"]
                    or request["expected_revision"] != index
                    or request["expected_active_bundle_id"] != active
                    or request["expected_parent_bundle_id"] != parent_id
                    or receipt["revision_after"] != index + 1):
                raise ValueError("atomic receipt lineage mismatch")
            identifier(request["operation_id"])
            if request["operation_id"] in operations:
                raise ValueError("operation identifier duplicated in ledger")
            operations.add(request["operation_id"])
            if request["action"] == "adopt" and active == parent_id:
                active = safe_id
                qualification = receipt["qualification"]
                expected_kind = "test_only" if state["mode"] == "test_only" else "qualified_scientific_research"
                if (qualification["kind"] != expected_kind
                        or qualification["evidence_sha256"] != request["evidence_sha256"]
                        or qualification["scientific_adoption"] is not (state["mode"] == "qualified_research")):
                    raise ValueError("adoption receipt qualification mismatch")
            elif request["action"] == "rollback" and active == safe_id and receipt["qualification"] is None:
                active = parent_id
            else:
                raise ValueError("invalid parent/safe transition")
            if receipt["active_bundle_id_after"] != active or request["target_bundle_id"] != active:
                raise ValueError("receipt target differs from active bundle")
            previous = entry["receipt_sha256"]
        if state["active_bundle_id"] != active:
            raise ValueError("active pointer differs from atomic journal")

    def _read(self):
        raw = regular_bytes(self.path / "state.json", self.protocol["maximum_state_bytes"])
        state = document(raw)
        self._validate(state)
        return state, digest(raw)

    def _snapshot(self, state, raw_sha):
        return dict(store_id=state["store_id"], mode=state["mode"], revision=state["revision"],
                    active_bundle_id=state["active_bundle_id"], baseline_bundle_id=state["baseline_bundle_id"],
                    protocol_sha256=self.protocol_sha, state_sha256=raw_sha,
                    last_receipt_sha256=state["history"][-1]["receipt_sha256"] if state["history"] else None)

    def snapshot(self):
        with self.locked():
            return self._snapshot(*self._read())

    def read_active(self):
        with self.locked():
            state, raw_sha = self._read()
            return self._snapshot(state, raw_sha), canonical(state["bundles"][state["active_bundle_id"]])

    def assert_current(self, snapshot):
        if self.snapshot() != snapshot:
            raise ValueError("consumer snapshot became stale; discard its output and replay")

    def request(self, action, operation_id, expected, *, evidence_sha256=None, reason="explicit_research_action"):
        identifier(operation_id)
        identifier(reason)
        if action not in ("adopt", "rollback") or type(expected["revision"]) is not int:
            raise ValueError("explicit action and integer revision required")
        if action == "adopt":
            identity(evidence_sha256)
        elif evidence_sha256 is not None:
            raise ValueError("rollback returns only the pinned original parent")
        return dict(action=action, operation_id=operation_id, store_id=identifier(expected["store_id"]),
                    mode=expected["mode"], protocol_sha256=identity(expected["protocol_sha256"]),
                    expected_revision=expected["revision"],
                    expected_active_bundle_id=identity(expected["active_bundle_id"]),
                    expected_parent_bundle_id=identity(expected["baseline_bundle_id"]),
                    target_bundle_id=self.protocol["bundles"]["safe_composite" if action == "adopt" else "parent_only"],
                    evidence_sha256=evidence_sha256, reason=reason)

    def apply(self, request, *, evidence_path=None):
        identifier(request["operation_id"])
        request_sha = digest(canonical(request))
        with self.locked():
            state, _ = self._read()
            for entry in state["history"]:
                prior = entry["receipt"]
                if prior["request"]["operation_id"] == request["operation_id"]:
                    if prior["request_sha256"] != request_sha:
                        raise ValueError("conflicting use of operation identifier")
                    # The original replace may have succeeded before directory
                    # fsync failed. Reconcile that boundary before acknowledging
                    # the retained receipt; never rewrite or reactivate its state.
                    self._sync_directory()
                    return dict(idempotent_retry=True, record=entry)
            if len(state["history"]) >= self.protocol["max_history"]:
                raise ValueError("history capacity reached; no unsafe eviction of retry identities")
            if (type(request["expected_revision"]) is not int
                    or request["store_id"] != state["store_id"] or request["mode"] != state["mode"]
                    or request["protocol_sha256"] != self.protocol_sha
                    or request["expected_revision"] != state["revision"]
                    or request["expected_active_bundle_id"] != state["active_bundle_id"]
                    or request["expected_parent_bundle_id"] != state["baseline_bundle_id"]):
                raise ValueError("stale parent or revision")
            qualification = None
            parent, safe = (self.protocol["bundles"][kind] for kind in ("parent_only", "safe_composite"))
            if request["action"] == "adopt" and state["active_bundle_id"] == parent and request["target_bundle_id"] == safe:
                if evidence_path is None:
                    raise ValueError("final execution evidence is required")
                function = qualify_fixture if state["mode"] == "test_only" else qualify_scientific
                qualification = function(evidence_path, request["evidence_sha256"], self.protocol)
            elif not (request["action"] == "rollback" and state["active_bundle_id"] == safe
                      and request["target_bundle_id"] == parent and request["evidence_sha256"] is None):
                raise ValueError("invalid research transition")
            receipt = dict(schema="hepta.composite-research-store.receipt.v1", store_id=state["store_id"],
                           mode=state["mode"], request=deepcopy(request), request_sha256=request_sha,
                           revision_after=state["revision"] + 1, active_bundle_id_after=request["target_bundle_id"],
                           previous_receipt_sha256=state["history"][-1]["receipt_sha256"] if state["history"] else None,
                           qualification=qualification, production_adoption=False)
            entry = dict(receipt=receipt, receipt_sha256=digest(canonical(receipt)))
            updated = deepcopy(state)
            updated["history"].append(entry)
            updated["revision"] += 1
            updated["active_bundle_id"] = request["target_bundle_id"]
            self._validate(updated)
            self._replace(updated)
            return dict(idempotent_retry=False, record=entry)
