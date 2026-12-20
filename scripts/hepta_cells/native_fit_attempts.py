"""Native fit deduplication through the existing LEARN ToolCell/owner journal.

One immutable source/manifest/method key maps to one owner request. The extra
table retains large input artifacts and the original host reply; intent,
pending, budget, settlement, and reconciliation remain the original owner's.
Completed fits grant no qualification. An unknown invocation is never rerun.
"""

import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .component_types import Partition, PendingExecution, _bounded_json, _hex, digest
from .deterministic import ToolCell, ToolInvocation, ToolReply
from .lifecycle import CellOwner
from .native_fit_requests import (
    LIBRARY_SHA256,
    MAX_REQUESTS,
    RUNTIME_SHA256,
    TOOL_NAME,
    capture_request,
    encode_request,
    method_record,
    native_buffers,
    request_key,
    require,
)


class NativeParameterLearningPort:
    def __init__(self, native, learner_partition):
        require(type(learner_partition) is Partition, "exact LEARN partition required")
        self.native, self.learner, self.owner = native, learner_partition, None
        self.method = method_record()
        self.method_digest = digest(self.method)
        self.cell = ToolCell(
            TOOL_NAME,
            self.method_digest,
            self,
            digest(["frozen-native-fit-host-capability.v1", self.method_digest]),
        )
        self._native_identity()

    def _native_identity(self):
        module = sys.modules.get(type(self.native).__module__)
        require(
            module is not None
            and type(self.native) is getattr(module, "NativeWideLeastSquares", None)
            and hasattr(module, "__file__")
            and hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
            == RUNTIME_SHA256
            and self.native.library_sha256 == LIBRARY_SHA256
            and hashlib.sha256(Path(self.native.library).read_bytes()).hexdigest()
            == LIBRARY_SHA256,
            "actual frozen native LS runtime/library identity differs",
        )
        require(method_record() == self.method, "native learner implementation changed")

    def attach(self, owner):
        require(
            type(owner) is CellOwner and owner.population_plan is not None,
            "planned CellOwner required",
        )
        require(not owner.db.in_transaction, "attach must own its transaction")
        self._native_identity()
        spec = owner.population_plan.spec(self.learner)
        require(
            spec.lineage == "LEARN"
            and spec.family == "deterministic"
            and spec.kernel == "tool_wrapper"
            and spec.trainable == "frozen"
            and json.loads(owner._cell(self.learner)["identity"])
            == asdict(self.cell.identity),
            "LEARN must retain this exact frozen fitting capability",
        )
        owner._begin()
        try:
            owner.db.execute(
                "CREATE TABLE IF NOT EXISTS native_fit_requests("
                "fit_key TEXT PRIMARY KEY,request TEXT NOT NULL,request_sha256 TEXT NOT NULL,"
                "operation TEXT,reply TEXT,reply_sha256 TEXT)"
            )
            owner.db.commit()
        except BaseException:
            owner.db.rollback()
            raise
        self.owner = owner
        return self.cell

    def prepare(self, target_partition):
        """Persist the complete unused frontier; no native invocation occurs."""
        require(
            self.owner is not None and not self.owner.db.in_transaction,
            "attached idle transaction boundary required",
        )
        self._native_identity()
        owner = self.owner
        owner._begin()
        try:
            request = capture_request(owner, target_partition, self.method)
            request["learner_partition"] = asdict(self.learner)
            key, encoded = request_key(request), encode_request(request)
            prior = owner.db.execute(
                "SELECT * FROM native_fit_requests WHERE fit_key=?", (key,)
            ).fetchone()
            checksum = hashlib.sha256(encoded.encode()).hexdigest()
            if prior is not None:
                require(
                    prior["request"] == encoded and prior["request_sha256"] == checksum,
                    "fit batch is already bound to a different retained request",
                )
            else:
                count = owner.db.execute(
                    "SELECT count(*) FROM native_fit_requests"
                ).fetchone()[0]
                require(
                    count < MAX_REQUESTS,
                    "bounded fit ledger is full; retained evidence cannot be evicted",
                )
                owner.db.execute(
                    "INSERT INTO native_fit_requests VALUES(?,?,?,NULL,NULL,NULL)",
                    (key, encoded, checksum),
                )
            owner.db.commit()
            return key
        except BaseException:
            owner.db.rollback()
            raise

    def submit(self, target_partition):
        key = self.prepare(target_partition)
        return self.owner.step(self.learner, self.cell, "fit:" + key, {"fit_key": key})

    def replay(self, key):
        """Historical request retry; it grants no current-frontier qualification."""
        self._row(key)
        return self.owner.step(self.learner, self.cell, "fit:" + key, {"fit_key": key})

    def recover(self, key):
        self._row(key)
        return self.owner.reconcile(
            self.learner, self.cell, "fit:" + key, self.cell.readback
        )

    def _row(self, key):
        _hex(key)
        require(self.owner is not None, "LEARN port must be attached")
        row = self.owner.db.execute(
            "SELECT * FROM native_fit_requests WHERE fit_key=?", (key,)
        ).fetchone()
        require(row is not None, "fit input artifact is not retained")
        request = json.loads(row["request"])
        require(
            encode_request(request) == row["request"]
            and hashlib.sha256(row["request"].encode()).hexdigest()
            == row["request_sha256"]
            and request_key(request) == key
            and request["method"] == self.method
            and request["learner_partition"] == asdict(self.learner),
            "fit request bytes or method binding changed",
        )
        if row["reply"] is not None:
            require(
                hashlib.sha256(row["reply"].encode()).hexdigest()
                == row["reply_sha256"],
                "fit reply bytes changed",
            )
        return row, request

    def request(self, key):
        """Return a decoded copy of the retained source/manifest input artifact."""
        return self._row(key)[1]

    def _invocation(self, invocation):
        require(
            type(invocation) is ToolInvocation
            and type(invocation.arguments) is dict
            and set(invocation.arguments) == {"fit_key"},
            "canonical fitting invocation required",
        )
        key = invocation.arguments["fit_key"]
        row, request = self._row(key)
        require(
            invocation.tool_name == TOOL_NAME
            and invocation.tool_digest == self.method_digest
            and invocation.component_digest == self.cell.identity.digest
            and invocation.partition_digest == self.learner.digest
            and invocation.request_id == "fit:" + key,
            "outer trigger IDs cannot create another invocation for one fit batch",
        )
        intent = self.owner.db.execute(
            "SELECT * FROM intents WHERE partition=? AND request=?",
            (self.learner.digest, invocation.request_id),
        ).fetchone()
        require(intent is not None, "fit invocation requires its actual owner intent")
        budget = json.loads(intent["budget"])
        expected = digest(
            [
                self.learner.digest,
                invocation.request_id,
                self.cell.identity.digest,
                TOOL_NAME,
                self.method_digest,
                {"fit_key": key},
                intent["generation"],
                budget["max_work_units"],
                budget["max_elapsed_ms"],
                json.loads(intent["view"]),
            ]
        )
        require(
            expected == invocation.operation_id
            and intent["generation"] == invocation.epoch
            and json.loads(intent["identity"]) == asdict(self.cell.identity)
            and json.loads(intent["payload"]) == {"fit_key": key}
            and budget["max_work_units"] == invocation.max_work_units
            and budget["max_elapsed_ms"] == invocation.deadline_ms,
            "fit operation differs from the original reserved intent",
        )
        return key, row, request

    def invoke(self, invocation):
        self._native_identity()
        owner = self.owner
        require(
            owner is not None and not owner.db.in_transaction,
            "invoke must own its transaction",
        )
        owner._begin()
        try:
            key, row, request = self._invocation(invocation)
            if row["operation"] is not None:
                require(
                    row["operation"] == invocation.operation_id,
                    "fit operation identity changed",
                )
                if row["reply"] is None:
                    raise PendingExecution(
                        "original fit outcome is unknown; readback must not repeat native"
                    )
                owner.db.commit()
                return ToolReply(**json.loads(row["reply"]))
            owner.db.execute(
                "UPDATE native_fit_requests SET operation=? WHERE fit_key=? AND operation IS NULL",
                (invocation.operation_id, key),
            )
            owner.db.commit()
        except BaseException:
            owner.db.rollback()
            raise
        source, workspace = native_buffers(request)
        result = self.native.call(source, workspace, label="fit:" + key)
        prior = [request["source"]["lambda_q8"], request["source"]["omega_q8"]]
        outcome = (
            "NoUpdate"
            if result["status"] == 0
            or result["status"] == 80
            and result["candidate"]["coefficients"] == prior
            else "Candidate"
            if result["status"] == 80
            else "Rejected"
        )
        reply = {
            "output": {
                "fit_key": key,
                "source_identity": request["source_identity"],
                "observation_manifest_digest": digest(request["manifest"]),
                "method_digest": self.method_digest,
                "outcome": outcome,
                "native_result": result,
                "qualification": None,
            },
            "work_units": len(request["dataset"]["observations"]),
        }
        encoded = _bounded_json(reply)
        owner._begin()
        try:
            current, _ = self._row(key)
            require(
                current["operation"] == invocation.operation_id
                and current["reply"] is None,
                "original fit completion changed",
            )
            owner.db.execute(
                "UPDATE native_fit_requests SET reply=?,reply_sha256=? WHERE fit_key=?",
                (encoded, hashlib.sha256(encoded.encode()).hexdigest(), key),
            )
            owner.db.commit()
        except BaseException:
            owner.db.rollback()
            raise
        return ToolReply(**reply)

    def readback(self, invocation):
        """Recover only original retained output and original measured cost."""
        _, row, _ = self._invocation(invocation)
        if row["operation"] is None or row["reply"] is None:
            return None
        require(
            row["operation"] == invocation.operation_id, "readback operation changed"
        )
        original = self.owner.db.execute(
            "SELECT elapsed_ns FROM attempts WHERE partition=? AND request=? AND phase='invocation' ORDER BY rowid LIMIT 1",
            (self.learner.digest, invocation.request_id),
        ).fetchone()
        return ToolReply(
            **json.loads(row["reply"]),
            original_elapsed_ns=original[0] if original else None,
        )
