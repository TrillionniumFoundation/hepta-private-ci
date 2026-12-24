"""Literal fixtures and in-memory artifact store; no native execution."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from hepta.hia_agent_store import wire

FUNCTION = "ndu_f64_word_proposal_v1"
SIGNATURE = {"params": ["u64", "u64", "u64"], "returns": ["u64"]}
PINS = {
    "workload_positive_12.json": "c14f9a2c3b7ed4d41cf1908a519c3da8ed37e44030fd1779e257714d886efd7e",
    "workload_negative_u64.json": "d727be41c8e919229f25984e09216069dc1a7d7dc49312c2738e37833154d292",
    "workload_above_u64_max.json": "9b335a6c271112c72c4f37abba09ce58c28782a124597c2dca4221282d2cb14b",
    "workload_floating_number.json": "596151055fc53565ffc05b4b0524b421e6f247c3046732c212e6385580a3c377",
    "workload_boolean_as_integer.json": "ea3eb3d24bfe6b4af6caeed56a54b1e7c89c7dfd77e2722e3d4ad856eb58799a",
}


def fixture(name):
    data = (Path(__file__).parent / "fixtures" / name).read_bytes()
    if sha256(data).hexdigest() != PINS[name]:
        raise AssertionError("original fixture identity differs")
    return json.loads(data)


class MemoryStore:
    def __init__(self, fail_kind=None, corrupt=False):
        self.fail_kind, self.corrupt = fail_kind, corrupt
        self.rows = []
        self.root = None
        self.db = Mock()

    def put(self, data, kind, metadata=None):
        if kind == self.fail_kind:
            raise OSError("literal store failure: " + kind)
        index = len(self.rows)
        ref = {"id": str(index), "sha256": sha256(data).hexdigest(),
               "uri": "fixture:" + str(index)}
        if self.corrupt and kind.startswith("process-stdout"):
            ref["sha256"] = "0" * 64
        self.rows.append((bytes(data), kind, deepcopy(metadata), dict(ref)))
        return ref

    def json(self, value, kind, metadata=None):
        return self.put(wire(value), kind, metadata)

    def receipt(self, ref):
        return json.loads(self.rows[int(ref["id"])][0])

    def get_json(self, _ref):
        return deepcopy(self.workload), {}


def service_fixture(workload):
    import time
    store = MemoryStore()
    store.workload = workload
    store.db.execute.return_value.fetchone.return_value = {"created_ns": str(time.time_ns())}
    context_ref = {"id": "ctx-fixture", "sha256": "1" * 64}
    context = {"baseline_core_sha256": None, "foreign_buffer_exports": [],
               "budget": {"max_total_wall_ms": 30000, "max_native_wall_ms": 10000,
                          "max_memory_bytes": "268435456"},
               "workload": {"id": "fixture-workload"}}
    metas = [{"output_kind": "shared", "context": context_ref,
              "signatures": {FUNCTION: deepcopy(SIGNATURE)}} for _ in range(2)]
    program = SimpleNamespace(sha256="2" * 64)
    args = {"request_key": "fixture-admission", "context": context_ref,
            "baseline_artifact": {"id": "baseline"},
            "candidate_artifact": {"id": "candidate"},
            "build_receipt": {}, "verification_receipts": []}
    lease = {"id": "lease-fixture", "slot": "fixture", "generation": "1",
             "artifact": args["baseline_artifact"]}
    def native(ref, *_):
        return b"not-an-executable", metas[ref["id"] == "candidate"], program
    fake = SimpleNamespace(
        store=store, _reject_hosted_execution=lambda: None,
        _scalar_delivery=lambda: False, _checked_execution=lambda: False,
        _context=lambda _: context, _native=native,
        _build_receipt=lambda *_: {}, _required_claims=lambda *_: {},
        _lease=lambda _: deepcopy(lease))
    return fake, args, metas, lease
