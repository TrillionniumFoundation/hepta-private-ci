"""Isolated consumer of the already qualified HIA fixed-gain shared image.

The six-word kernel, its object, Core and original proof bytes are immutable.
Python checks the domain and supplies integer quotient witnesses; the complete
gain/rounding calculation executes in HIA-generated machine code. This consumer
does not change HIA profiles, adopt a runtime slot or claim production authority.
"""

import _ctypes
import ctypes
import hashlib
import json
from pathlib import Path
import platform
import tempfile
import threading


STATE_MAX = (1 << 32) - 1
NOISE_MAX = (1 << 30) - 1
FUNCTION = "cell_fixed_gain_step"
EVIDENCE_RELATIVE = (
    "research/cell_system_review_20261229/continuation_7ecbb/graph_gain/"
    "hia_fixed_gain_cmov"
)
PINS = {
    "canonical.core.json": (6245, "1cedc468b4b2fc84b263b7d6c78429e74f5fc071c1690e0a1718701a1bf3cf83"),
    "native.o": (2536, "a39c26e64006ac432e18f3f4277bb21c0aafaeff35b711711cb07be0b9f0fe95"),
    "native.so": (13728, "525ac3d5a98e3c8ff55d4c02379f943cfd33766f5b62f811b876707756030c31"),
    "NATIVE_EVIDENCE.json": (36319, "0c7b042bd2c4d17d7144d42522bf175aa307c2c66c86675041d31a70576150c8"),
    "build_receipt.json": (9687, "b96f78486a332ec505c7f5d978462ca04bb392f0997252d53b6b7f5b34ae1ed7"),
    "evaluation_receipt.json": (2233, "4feef1ad1dd8154a44ab8b5a616d435ed3c7070b5de2e22a6adadf1a145955af"),
    "CMOV_REVIEW.json": (26156, "31f80df4c1a533444c7e674fbaea42b691920a86564aad1f14a0a011dbe51b4c"),
}


def evidence_directory():
    return Path(__file__).resolve().parents[3] / EVIDENCE_RELATIVE


def checked_evidence(directory):
    """Read exact previously qualified bytes, without compiler/solver execution."""
    data = {}
    for name, (size, digest) in PINS.items():
        with (Path(directory) / name).open("rb") as stream:
            raw = stream.read(size + 1)
        if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f"fixed HIA evidence identity differs: {name}")
        data[name] = raw
    core_hash, image_hash = PINS["canonical.core.json"][1], PINS["native.so"][1]
    proof = json.loads(data["NATIVE_EVIDENCE.json"])
    build = json.loads(data["build_receipt.json"])
    evaluation = json.loads(data["evaluation_receipt.json"])
    review = json.loads(data["CMOV_REVIEW.json"])
    binding = proof["artifact_binding"]
    claims = review["proof_and_binding"]["required_claims"]
    if (proof["outcome"] != "proved"
            or proof["method"] != "independent_safe_core_machine_validation"
            or binding["candidate_core_sha256"] != core_hash
            or binding["final_image_sha256"] != image_hash
            or binding["object_sha256"] != PINS["native.o"][1]
            or build["core_sha256"] != core_hash
            or build["native_artifact"]["sha256"] != image_hash
            or evaluation["candidate_artifact"]["sha256"] != image_hash
            or not evaluation["report_complete"]
            or not evaluation["planned_workload_complete"]
            or not evaluation["termination_confirmed"]
            or {item["claim"] for item in claims} != {
                "core_admission", "behavior_equivalence", "encoding_check", "lowering_refinement"}
            or any(item["status"] != "proved" for item in claims)):
        raise ValueError("fixed HIA proof/build/evaluation binding differs")
    return data


class NativeFixedGain:
    """Synchronous local FFI, separate from production Cell owners or HIA slots."""

    def __init__(self, directory=None):
        self._lock = threading.RLock()
        self._temporary = None
        self._library = None
        self._native = None
        self._handle = None
        self.native_calls = 0
        self.closed = True
        if platform.system() != "Linux" or platform.machine() not in ("x86_64", "AMD64"):
            raise OSError("retained HIA image requires Linux x86-64")
        data = checked_evidence(evidence_directory() if directory is None else directory)
        # Load the checked snapshot, not a subsequently reopened source path.
        self._temporary = tempfile.TemporaryDirectory(prefix="hepta-fixed-gain-")
        self._snapshot_path = Path(self._temporary.name) / "fixed_gain.so"
        try:
            self._snapshot_path.write_bytes(data["native.so"])
            self._snapshot_path.chmod(0o500)
            self._library = ctypes.CDLL(str(self._snapshot_path))
            self._handle = self._library._handle
            self._native = getattr(self._library, FUNCTION)
            self._native.argtypes = [ctypes.c_uint64] * 6
            self._native.restype = ctypes.c_uint64
            self.closed = False
        except BaseException:
            self.close()
            raise

    def step(self, x, y, mode, noise):
        with self._lock:
            if self.closed:
                raise RuntimeError("native fixed-gain consumer is closed")
            if any(type(value) is not int for value in (x, y, mode, noise)):
                raise ValueError("state, mode and noise require exact integers")
            if not (0 <= x <= STATE_MAX and 0 <= y <= STATE_MAX
                    and 0 <= mode <= 1 and 0 <= noise <= NOISE_MAX):
                raise ValueError("input outside qualified fixed-gain domain")
            try:
                result = int(self._native(x, y, x // 8, y // 8, mode, noise))
            except BaseException:
                self.close()
                raise
            self.native_calls += 1
            if not 0 <= result <= STATE_MAX:
                self.close()
                raise ArithmeticError("HIA fixed-gain output outside proved range")
            return result

    def close(self):
        with self._lock:
            self.closed = True
            self._native = None
            self._library = None
            handle, self._handle = self._handle, None
            temporary, self._temporary = self._temporary, None
            try:
                if handle is not None:
                    _ctypes.dlclose(handle)
            finally:
                if temporary is not None:
                    temporary.cleanup()

    def __enter__(self):
        with self._lock:
            if self.closed:
                raise RuntimeError("native fixed-gain consumer is closed")
            return self

    def __exit__(self, *_):
        self.close()

    def describe(self):
        return {
            "function": FUNCTION,
            "native_calls": self.native_calls,
            "pins": {name: {"bytes": size, "sha256": digest}
                     for name, (size, digest) in PINS.items()},
            "native_scope": "fixed-gain arithmetic and upward rounding",
            "python_scope": "domain checks, quotient witnesses, scheduling and FFI",
            "proof_scope": "retained scalar all-input refinement under its caller/loader/model assumptions",
            "new_independent_proof_run": False,
            "runtime_slot_changed": False,
            "production_cell_installed": False,
        }
