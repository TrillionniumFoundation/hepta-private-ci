# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Use only the retained scalar ABI; no new runner or lease authority."""
from hashlib import sha256
import json
import time
from owner_metadata_v2 import OwnerRejected, wire

FUNCTION = "ndu_f64_word_proposal_v1"
EXPONENT = 0x7ff0000000000000
OBSERVED_INSTALLATION = {
    "backend_sha256": "929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe",
    "catalog_sha256": "61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8",
    "worker_sha256": "7f767953145e722f4cf62cbb4e3617fa2f9b388f3940ad926b5bb9a7309ae642",
}


def frozen(value):
    return json.loads(wire(value))


def require(condition, code):
    if not condition:
        raise OwnerRejected(code, code)


def digest(value):
    return type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def finite_word(value):
    return type(value) is int and 0 <= value < 1 << 64 and value & EXPONENT != EXPONENT


class ScalarLeaseBackend:
    """Host-local service adapter. Construction reads; invoke is the only native effect.

    The caller must already hold an admitted lease and a qualified Core identity.
    This adapter never acquires/releases/adopts or substitutes an execution backend.
    """
    def __init__(self, service, lease, *, qualified_core_sha256):
        require(digest(qualified_core_sha256), "E_F64_CORE_BINDING")
        self.service = service
        self.lease = frozen(lease)
        self.core_sha256 = qualified_core_sha256
        self.cap_ms = self.inspect()

    def inspect(self):
        service = self.service
        require(service.catalog_sha256 == OBSERVED_INSTALLATION["catalog_sha256"],
                "E_F64_CATALOG")
        require(all(service.identities.get(k) == v for k, v in OBSERVED_INSTALLATION.items()
                    if k != "catalog_sha256"), "E_F64_INSTALLATION")
        # These existing read-only helpers revalidate the retained row, native
        # artifact, admitted program, signatures and context. They grant no lease.
        lease = service._lease(frozen(self.lease))
        require(wire(lease) == wire(self.lease), "E_F64_LEASE")
        _, metadata, program = service._native(lease["artifact"])
        require(metadata["output_kind"] == "shared" and program.sha256 == self.core_sha256,
                "E_F64_CORE_BINDING")
        signature = metadata["signatures"].get(FUNCTION)
        require(type(signature) is dict and signature.get("params") == ["u64"] * 3
                and signature.get("returns") == ["u64"] and not signature.get("abi"),
                "E_F64_SCALAR_ABI")
        context = service._context(metadata["context"])
        cap = context["budget"]["max_native_wall_ms"]
        require(type(cap) is int and 1 <= cap <= 10000, "E_F64_CONTEXT_CAP")
        return cap

    def read(self, reference):
        data = self.service.store.get(frozen(reference))[0]
        require(sha256(data).hexdigest() == reference["sha256"], "E_F64_ARTIFACT")
        return data

    def put(self, data, kind, metadata):
        return self.service.store.put(data, kind, frozen(metadata))

    def invoke_word(self, expected, observed, replacement, *, observe):
        require(all(type(v) is int and 0 <= v < 1 << 64
                    for v in (expected, observed, replacement)), "E_F64_WORD_RANGE")
        require(self.inspect() == self.cap_ms, "E_F64_CONTEXT_CHANGED")
        started = time.monotonic_ns()
        result = self.service.invoke_lease(frozen(self.lease), FUNCTION,
                                           [expected, observed, replacement])
        elapsed = time.monotonic_ns() - started
        observation = {"result": frozen(result), "host_call_wall_ns": elapsed,
                       "native_cpu_ns": None, "retained_call_cap_ms": self.cap_ms}
        require(len(wire(observation)) <= 65536, "E_F64_RECEIPT_LIMIT")
        observe(observation)
        require(type(result) is dict and result.get("termination_confirmed") is True,
                "E_F64_TERMINATION")
        require(wire(result.get("artifact")) == wire(self.lease["artifact"])
                and type(result.get("generation")) is int
                and result["generation"] == self.lease["generation"], "E_F64_RETURN_LEASE")
        require(result.get("status") == "returned" and type(result.get("values")) is list
                and len(result["values"]) == 1, "E_F64_RETURN")
        value = result["values"][0]
        require(type(value) is int and 0 <= value < 1 << 64, "E_F64_RETURN_WORD")
        return value, observation
