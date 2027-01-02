# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Durable parameter ownership over the existing HIA borrowed-buffer lease API.

The kernel owns disposable native allocations. This controller owns immutable
parameter generations and serializes their publication, not raw process pointers.
It is an integration component; it does not install an MCP deployment or decide
scientific model quality. A trusted, evidence-checking quality callback is required.
"""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import struct

from word_patch import MAX_EDITS, MAX_WORDS, TARGET, finite, pack


WSP_FINISH_GUARD_HOOK = 1


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


class OwnerRejected(Exception):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


class SnapshotOwner:
    """One durable namespace, code lease, and complete parameter object.

    Backend.read(ref) must verify the exact retained artifact. Backend.invoke is
    HIAAgentService.invoke_lease, which freezes caller data and owns native buffers.
    Unknown operations retain their reservation and cannot be replayed as new work.
    Model application is a separate, explicit caller responsibility.
    """

    def __init__(self, database, backend, *, quality_validator):
        self.backend = backend
        self.quality_validator = quality_validator
        self.db = sqlite3.connect(str(database), timeout=15, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript("""
          CREATE TABLE IF NOT EXISTS head(id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS versions(generation INTEGER PRIMARY KEY, body TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS operations(request_key TEXT PRIMARY KEY,
            request_sha256 TEXT NOT NULL, phase TEXT NOT NULL, request TEXT NOT NULL, reply TEXT);
        """)

    def close(self):
        self.db.close()

    def _json(self, value):
        return wire(value).decode()

    def read(self, ref):
        data = self.backend.read(ref)
        if sha256(data).hexdigest() != ref["sha256"]:
            raise OwnerRejected("E_WSP_ARTIFACT", "retained parameter identity changed")
        return data

    def inspect(self):
        row = self.db.execute("SELECT body FROM head WHERE id=1").fetchone()
        if row is None:
            raise OwnerRejected("E_WSP_UNINITIALIZED", "parameter owner is not initialized")
        return json.loads(row["body"])

    def initialize(self, artifact):
        artifact = json.loads(wire(artifact))
        data = self.read(artifact)
        if not 8 <= len(data) <= MAX_WORDS * 8 or len(data) % 8:
            raise OwnerRejected("E_WSP_SHAPE", "parameter object is not bounded F64 words")
        if not all(finite(x) for x in struct.unpack("<%dQ" % (len(data)//8), data)):
            raise OwnerRejected("E_WSP_NONFINITE", "parameter object contains non-finite words")
        head = {"generation": 0, "epoch": 0, "artifact": artifact,
                "byte_length": len(data), "state": "ready", "reservation": None,
                "pending_stage": None}
        self.db.execute("BEGIN IMMEDIATE")
        try:
            if self.db.execute("SELECT 1 FROM head").fetchone():
                raise OwnerRejected("E_WSP_EXISTS", "owner already has a parameter object")
            self.db.execute("INSERT INTO head VALUES(1,?)", (self._json(head),))
            self.db.execute("INSERT INTO versions VALUES(0,?)", (self._json(head),))
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        return head

    def _replay(self, key, request):
        if type(key) is not str or not 1 <= len(key) <= 200:
            raise OwnerRejected("E_WSP_REQUEST", "invalid operation identity")
        digest = sha256(wire(request)).hexdigest()
        row = self.db.execute("SELECT * FROM operations WHERE request_key=?", (key,)).fetchone()
        if row is None:
            return None
        if row["request_sha256"] != digest:
            raise OwnerRejected("E_WSP_REQUEST_CONFLICT", "key binds different request bytes")
        if row["phase"] == "complete":
            return json.loads(row["reply"])
        raise OwnerRejected("E_WSP_UNKNOWN", "observe original operation; execution is not replayable")

    def _begin(self, key, request, expected, state):
        digest = sha256(wire(request)).hexdigest()
        self.db.execute("BEGIN IMMEDIATE")
        try:
            replay = self._replay(key, request)
            if replay is not None:
                self.db.execute("COMMIT")
                return replay
            head = self.inspect()
            # Python value equality conflates bool/int and int/float. Authority
            # is the entire canonical typed wire object, not numeric equality.
            if wire(head) != wire(expected):
                raise OwnerRejected("E_WSP_STALE", "parameter generation, epoch or full artifact changed")
            if head["reservation"] is not None or head["state"] != state:
                raise OwnerRejected("E_WSP_BUSY", "parameter owner is reserved or awaiting quality")
            self.db.execute("INSERT INTO operations VALUES(?,?, 'intent',?,NULL)",
                            (key, digest, self._json(request)))
            reserved = {**head, "reservation": key}
            self.db.execute("UPDATE head SET body=? WHERE id=1", (self._json(reserved),))
            self.db.execute("COMMIT")
            return None
        except BaseException:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise

    def _guard_finish_locked(self, key, original, result, updated):
        """Optional recovery guard inside this owner's ORIGINAL transaction."""
        return None

    def _finish(self, key, original, result, updated=None):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            completed = self._guard_finish_locked(key, original, result, updated)
            if completed is not None:
                self.db.execute("COMMIT")
                return completed
            if wire(self.inspect()) != wire({**original, "reservation": key}):
                raise OwnerRejected("E_WSP_RESERVATION", "reserved parameter object changed")
            head = updated or original
            if updated is not None and updated["generation"] != original["generation"]:
                self.db.execute("INSERT INTO versions VALUES(?,?)",
                                (head["generation"], self._json(head)))
            result = {**result, "head": head}
            self.db.execute("UPDATE head SET body=? WHERE id=1", (self._json(head),))
            self.db.execute("UPDATE operations SET phase='complete',reply=? WHERE request_key=?",
                            (self._json(result), key))
            self.db.execute("COMMIT")
            return result
        except BaseException:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise

    def _unknown(self, key):
        self.db.execute("UPDATE operations SET phase='unknown' WHERE request_key=? "
                        "AND phase IN ('intent','unknown')", (key,))

    def _invoke(self, lease, before, edits):
        words = list(struct.unpack("<%dQ" % (len(before)//8), before))
        if len(edits) > MAX_EDITS:
            raise OwnerRejected("E_WSP_EDITS", "too many parameter edits")
        for edit in edits:
            if type(edit) not in (list, tuple) or len(edit) != 3 or any(
                    type(x) is not int or not 0 <= x < 1 << 64 for x in edit):
                raise OwnerRejected("E_WSP_EDITS", "edits require unsigned word triples")
        raw = pack(words, words, edits)
        result = self.backend.invoke(lease, TARGET, [
            {"bytes_hex": raw.hex()}, {"byte_length": len(before), "fill_byte": 165}])
        if result.get("termination_confirmed") is not True:
            raise RuntimeError("native outcome has no confirmed termination")
        if result.get("artifact") != lease["artifact"] or result.get("generation") != lease["generation"]:
            raise RuntimeError("native observation does not bind the admitted code lease")
        buffers = result.get("buffers", [])
        if len(buffers) != 2 or [x.get("argument") for x in buffers] != [0, 1]:
            raise RuntimeError("native observation omitted exact input/output buffers")
        input_raw, output_raw = (self.read(x["artifact"]) for x in buffers)
        if input_raw != raw or buffers[0].get("kind") != "readbuf" or buffers[1].get("kind") != "mutbuf":
            raise RuntimeError("native snapshot input or buffer ownership changed")
        if len(output_raw) != len(before):
            raise RuntimeError("native output has wrong extent")
        if result.get("status") != "returned" or result.get("values") != [0]:
            raise OwnerRejected("E_WSP_NATIVE_REJECTED", self._json({
                "status": result.get("status"), "values": result.get("values"),
                "output_unchanged": output_raw == b"\xa5" * len(before)}))
        expected = words[:]
        for index, old, new in edits:
            if index >= len(words) or words[index] != old or not finite(new):
                raise RuntimeError("successful native call accepted invalid patch")
            expected[index] = new
        if output_raw != struct.pack("<%dQ" % len(expected), *expected):
            raise RuntimeError("native output differs from exact authorized word replacement")
        return buffers[1]["artifact"], output_raw, result

    def stage(self, key, expected, lease, edits, *, candidate_sha256):
        # Caller objects may be shared with an Agent or another thread. The
        # durable request, native invocation and published provenance must all
        # use the same admitted values after this boundary.
        expected, lease, edits = json.loads(wire([expected, lease, edits]))
        request = {"action": "stage", "expected": expected, "lease": lease,
                   "edits": edits, "candidate_sha256": candidate_sha256}
        replay = self._begin(key, request, expected, "ready")
        if replay is not None:
            return replay
        try:
            before = self.read(expected["artifact"])
            artifact, raw, invocation = self._invoke(lease, before, edits)
            if sha256(raw).hexdigest() != candidate_sha256:
                raise OwnerRejected("E_WSP_CANDIDATE", "native candidate differs from planned object")
            head = {**expected, "generation": expected["generation"] + 1,
                    "epoch": expected["epoch"] + 1, "artifact": artifact,
                    "state": "quality_pending", "pending_stage": key}
            return self._finish(key, expected, {"status": "staged", "parent": expected,
                "code_lease": lease, "edits": edits, "invocation": invocation,
                "model_quality_admitted": False, "production_applied": False}, head)
        except OwnerRejected as exc:
            return self._finish(key, expected, {"status": "rejected", "code": exc.code,
                                               "message": str(exc)})
        except BaseException:
            self._unknown(key)
            raise

    def decide(self, key, expected, decision_artifact):
        expected, decision_artifact = json.loads(wire([expected, decision_artifact]))
        request = {"action": "decide", "expected": expected, "decision_artifact": decision_artifact}
        # Completed decisions remain replayable after an evidence service is
        # unavailable or changes. The transactional _begin repeats this check
        # after the callback to fence a concurrent completion or conflicting key.
        replay = self._replay(key, request)
        if replay is not None:
            return replay
        # The checker, not the Agent's accepted boolean, interprets evidence.
        decision = json.loads(wire(self.quality_validator(self.read(decision_artifact))))
        row = self.db.execute("SELECT reply FROM operations WHERE request_key=?",
                              (expected["pending_stage"],)).fetchone()
        if row is None or row["reply"] is None:
            raise OwnerRejected("E_WSP_STAGE", "missing completed stage provenance")
        stage = json.loads(row["reply"])
        parent = stage["parent"]
        if decision.get("candidate_sha256") != expected["artifact"]["sha256"] or decision.get(
                "parent_sha256") != parent["artifact"]["sha256"]:
            raise OwnerRejected("E_WSP_QUALITY_BINDING", "quality evidence refers to another parameter object")
        if type(decision.get("accepted")) is not bool or decision.get("evaluation_complete") is not True:
            raise OwnerRejected("E_WSP_QUALITY_INCOMPLETE", "quality evaluation is not complete")
        replay = self._begin(key, request, expected, "quality_pending")
        if replay is not None:
            return replay
        try:
            if decision["accepted"]:
                head = {**expected, "epoch": expected["epoch"] + 1,
                        "state": "ready", "pending_stage": None}
                return self._finish(key, expected, {"status": "quality_accepted",
                    "decision_artifact": decision_artifact, "production_applied": False}, head)
            before = self.read(expected["artifact"])
            inverse = [[i, new, old] for i, old, new in stage["edits"]]
            artifact, restored, invocation = self._invoke(stage["code_lease"], before, inverse)
            if restored != self.read(parent["artifact"]):
                raise RuntimeError("inverse did not restore the entire exact parent object")
            head = {**expected, "generation": expected["generation"] + 1,
                    "epoch": expected["epoch"] + 1, "artifact": artifact,
                    "state": "ready", "pending_stage": None}
            return self._finish(key, expected, {"status": "quality_rejected_rolled_back",
                "decision_artifact": decision_artifact, "invocation": invocation,
                "complete_parent_restored": True, "parent_sha256": parent["artifact"]["sha256"],
                "production_applied": False}, head)
        except BaseException:
            # A rejected rollback must retain its reservation. Publishing the
            # staged candidate as ready would silently turn failure into adoption.
            self._unknown(key)
            raise
