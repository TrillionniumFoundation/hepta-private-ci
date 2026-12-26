"""Explicit native inference provider for the exact original SemanticComponent."""

import ctypes
from dataclasses import asdict, replace
from fractions import Fraction
import hashlib
from pathlib import Path
import platform
import struct
import time

import numpy as np

from hepta_cells.bundle import Bundle
from hepta_cells.component_types import CellError, digest
from hepta_cells.semantic import CallableFeatureBackend, SemanticCell, SharedSemanticPool
from hepta_cells.semantic_component import SemanticComponent, semantic_components
from pins import HERE, ROOT, sha

Q = 1 << 24
THETA = (12631769, 16455633, -34226729, 7916317, -970537)
KERNEL = {"source_commit": "616e2c1794badfeca74f1a612eef00a3b04f12ad",
          "source_sha256": "88e28ad51f9801f0cbdb11ef0d8049a9e4d7f1b0e2f04eb386cf329c2a455f68",
          "core_sha256": "3275fb82a8c92c5cd225d77cab3971bba1931d2368c48bf9d638a8f70b7b7795",
          "elf_sha256": "f8f821cacd077b054a7f6c7fc3cda6f78472651782a328d5f854b94bfe64ef1a",
          "abi": "HIFQ24V1", "entrypoint": "cell_linear_infer", "reused_qualified_artifact": True}
NUMERIC = {"schema": "hepta.native-mem-raw-q48.v1", "feature_coordinates": ["cue0", "cue1", "cue2", "cue3", "bias1"],
           "feature_quantization": "exact binary64 to Q24 ties-to-even; bias exactly one", "feature_absolute_bound": 4,
           "parameters_q24": list(THETA), "probability_logit": "native raw Q48 accumulator divided by 2^48",
           "two_logits": "symmetric -A/2^49,+A/2^49", "host_probability": "original binary64 softmax",
           "rounded_q24_logit": "diagnostic only", "raw_choice": "diagnostic only; class1 iff raw accumulator positive",
           "maximum_absolute_accumulator": 4 * Q * sum(abs(x) for x in THETA[:4]) + Q * abs(THETA[4])}


def require(condition, message):
    if not condition:
        raise CellError(message)


def parameters(component):
    return head_parameters(component._cell.head)


def head_parameters(head):
    require(head.second is None and head.first.shape == (4, 2) and head.bias.shape == (2,), "unsupported native head shape")
    theta = np.r_[head.first[:, 1] - head.first[:, 0], head.bias[1] - head.bias[0]]
    require(np.array_equal(theta * Q, THETA) and np.array_equal(head.first[:, 0], -head.first[:, 1])
            and head.bias[0] == -head.bias[1], "native execution changed frozen parameters")
    return theta


class NativeForward:
    def __init__(self, library, core):
        self.path, self.core = Path(library).resolve(), Path(core).resolve()
        self.calls = 0
        self.identity = dict(KERNEL)
        self.assert_frozen()
        self._library = ctypes.CDLL(str(self.path))
        self._function = self._library.cell_linear_infer
        self._function.argtypes, self._function.restype = [ctypes.c_void_p, ctypes.c_uint64], ctypes.c_uint64

    def assert_frozen(self):
        require(platform.system() == "Linux" and platform.machine() == "x86_64", "unsupported native host")
        require(sha(self.path) == KERNEL["elf_sha256"] and sha(self.core) == KERNEL["core_sha256"]
                and sha(ROOT / "qualification/cell-hia-native-inference/linear_q24.hepta") == KERNEL["source_sha256"],
                "native source/Core/ELF identity differs")

    def infer(self, cue):
        self.assert_frozen()
        values = np.asarray(cue, dtype=np.float64)
        require(values.shape == (4,) and np.isfinite(values).all() and np.abs(values).max() <= 4, "native cue domain differs")
        features = [round(Fraction.from_float(float(value)) * Q) for value in values] + [Q]
        raw = struct.pack("<8Q", int.from_bytes(b"HIFQ24V1", "little"), 1, 5, 0, 111, 222, 333, 0)
        raw += b"".join(struct.pack("<2q", weight, value) for weight, value in zip(THETA, features))
        owned = ctypes.create_string_buffer(b"A" + raw + b"Z")
        self.calls += 1
        status = int(self._function(ctypes.addressof(owned) + 1, len(raw)))
        actual = owned.raw[1:1 + len(raw)]
        require(status == 0 and owned.raw[:1] == b"A" and owned.raw[-2:-1] == b"Z", "native forward failed")
        unchanged = bytearray(actual)
        unchanged[32:56] = raw[32:56]
        require(bytes(unchanged) == raw, "native inference changed input fields")
        accumulator, rounded, choice = struct.unpack_from("<2qQ", actual, 32)
        require(abs(accumulator) <= NUMERIC["maximum_absolute_accumulator"] < 2**53 and choice in (0, 1), "native output domain differs")
        # Integer A is exactly representable here; power-of-two scaling is exact.
        logits = np.asarray([-accumulator / (2 * Q * Q), accumulator / (2 * Q * Q)])
        return logits, {"input_hex": raw.hex(), "output_hex": actual.hex(), "status": status,
                        "features_q24": features, "accumulator_q48": accumulator,
                        "rounded_logit_q24": rounded, "raw_choice": choice}


def contract(kernel):
    return {"schema": "hepta.native-semantic-provider.v1", "kernel": kernel.identity,
            "numeric": NUMERIC, "implementation_sha256": sha(HERE / "native_provider.py"),
            "component_class": "original exact SemanticComponent", "provider_class": "NativeQ24SemanticPool"}


def native_binding(source, provider_contract):
    return replace(source._cell.binding, model=digest(provider_contract), numeric_profile=digest(NUMERIC))


class NativeQ24SemanticPool(SharedSemanticPool):
    """A new explicit provider; no global or admitted-instance monkeypatching."""
    def __init__(self, binding, kernel):
        super().__init__()
        self.kernel, self.contract = kernel, contract(kernel)
        self.register_backend(CallableFeatureBackend(binding, 4,
            lambda rows: np.asarray(rows, dtype=np.float64), lambda: binding.base))

    def predict_batch(self, requests):
        with self._lock:
            requests = list(requests)
            require(len(requests) == 1, "native provider admits one original component invocation")
            cell, inputs = requests[0]
            backend, domain, items, input_bytes, working = self._prepare(cell, inputs)
            require(domain is None and len(items) <= self.batch_limits[1] and input_bytes <= self.batch_limits[2]
                    and working <= self.batch_limits[3], "native provider batch budget differs")
            require(cell.binding.model == digest(self.contract) and cell.binding.numeric_profile == digest(NUMERIC), "native numeric binding differs")
            require(self.contract == contract(self.kernel), "native provider implementation changed")
            head_parameters(cell.head)
            cell._used_items += len(items)
            started = time.perf_counter_ns()
            features = backend.encode(tuple(item.copy() for item in items))
            records = [self.kernel.infer(row) for row in features]
            outputs = np.asarray([item[0] for item in records])
            return [outputs], [{"binding": cell.binding.batch_key, "items": len(items),
                "feature_array_bytes": int(features.nbytes), "host_wall_ns": time.perf_counter_ns() - started,
                "gpu_memory_measured": False, "native_provider_digest": digest(self.contract),
                "native_calls": len(items), "native_rows": [item[1] for item in records]}]


def make_target(source, kernel, *, head=None, numeric=None, saved_bundle=None):
    binding = native_binding(source, contract(kernel))
    if numeric is not None:
        binding = replace(binding, numeric_profile=numeric)
    pool = NativeQ24SemanticPool(binding, kernel)
    old = source._cell
    cell = SemanticCell(old.cell_id, binding, head or old.head, old.objective, old.budget)
    # No training occurred. Preserve the existing parameter-training lineage.
    # Immediate execution succession is recorded by migrate_execution itself.
    bundle = Bundle("artifact:mem:native-execution", source.bundle.generation + 1,
        semantic_components(cell), source.bundle.training_lineage, source.bundle.rollback_predecessor)
    require(saved_bundle is None or bundle.record() == saved_bundle, "restored native target bundle differs")
    return SemanticComponent(pool, cell, bundle)
