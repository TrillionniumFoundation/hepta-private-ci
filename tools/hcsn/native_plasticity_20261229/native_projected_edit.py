"""Candidate-only consumer of the retained HIA projected-edit scalar ELF.

Python validates inputs and evidence; all projection arithmetic runs in native
code. This module has no Cell owner, parameter store, learner or adoption port.
"""

import _ctypes
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import stat
import sys
import tempfile
import threading


LIMIT = (1 << 32) - 1
FUNCTION = "cell_projected_edit_u32"
EVIDENCE_RELATIVE = "research/cell_system_review_20261229/native_plasticity_integration"
PINS = {
    "inputs/canonical.core.json": (1732, "fc9ccc742cee8bd12e4f962d8eba7f1add1d078647e76afbd748ce3899ad9d27"),
    "inputs/workload.json": (58508, "fddb5dfae711d897d821301c75ec2c2cdd204aacef24371f12da4db12199388c"),
    "native.o": (1368, "9838ea55100463cbff6b18386706e79becf56c4f473901a7e300c66e47b86fdb"),
    "native.so": (13728, "6538729a9b496df07653e073ff16a0f86d7e2c6c5b576be528321457baf03cc6"),
    "build_receipt.json": (8694, "e6517dd992dfc925c0d0e1ad6069d6d3f82d9b8a4c29cdd31ff3354914437585"),
    "NATIVE_EVIDENCE.json": (31690, "ee02e5e358c5c0cfe19b3811ac957254ef433c726a87a1a92f63a5dc75565306"),
    "workflow/core_verify_result.json": (12232, "1fcbef8c939d72dfabfbb5f92a4e433e0aee876812d64aa991f719b9de45136a"),
    "workflow/native_verify_result.json": (17186, "89c95bd2028076cc81a7394147e76926eb9562dda67aeb05231a22e97c800626"),
    "evaluation_result.json": (1492, "3b18c1c78bd97c400afa89a3c1c839fd0de32c8c4e3018fe64155c58d7fdbb2a"),
    "evaluation_receipt.json": (2233, "232a0eedbc6fa3b58cb8018df6d7288f1d47b5020a96cad0ffb6af509e93bd90"),
}


class EvidenceMismatch(ValueError):
    """The exact retained evidence required by this consumer is unavailable."""


def evidence_directory():
    """Default for installation in tools/hcsn/native_plasticity_20261229."""
    return Path(__file__).resolve().parents[3] / EVIDENCE_RELATIVE


def _read_pinned(directory):
    data = {}
    for name, (size, digest) in PINS.items():
        try:
            flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK
            descriptor = os.open(Path(directory) / name, flags)
            with os.fdopen(descriptor, "rb") as stream:
                info = os.fstat(stream.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_size != size:
                    raise EvidenceMismatch(f"retained HIA evidence size/type differs: {name}")
                raw = stream.read(size + 1)
        except OSError as error:
            raise EvidenceMismatch(f"cannot read retained HIA evidence: {name}") from error
        if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
            raise EvidenceMismatch(f"retained HIA evidence identity differs: {name}")
        data[name] = raw
    return data


def checked_evidence(directory):
    """Bind the original Core/object/ELF and four retained proof outcomes."""
    data = _read_pinned(directory)
    core_hash = PINS["inputs/canonical.core.json"][1]
    image_hash = PINS["native.so"][1]
    object_hash = PINS["native.o"][1]
    build_hash = PINS["build_receipt.json"][1]
    proof = json.loads(data["NATIVE_EVIDENCE.json"])
    build = json.loads(data["build_receipt.json"])
    evaluation = json.loads(data["evaluation_receipt.json"])
    report = json.loads(data["evaluation_result.json"])
    binding = proof["artifact_binding"]
    if (proof["outcome"] != "proved"
            or proof["method"] != "independent_safe_core_machine_validation"
            or binding["candidate_core_sha256"] != core_hash
            or binding["final_image_sha256"] != image_hash
            or binding["object_sha256"] != object_hash
            or binding["build_receipt"]["sha256"] != build_hash
            or binding["entry_symbols"] != [FUNCTION]
            or binding["foreign_buffer_exports"] != []
            or build["core_sha256"] != core_hash
            or build["object_sha256"] != object_hash
            or build["native_artifact"]["sha256"] != image_hash
            or build["signatures"] != {FUNCTION: {"params": ["u64"] * 4, "returns": ["u64"]}}
            or evaluation["candidate_core_sha256"] != core_hash
            or evaluation["candidate_artifact"]["sha256"] != image_hash
            or evaluation["build_receipt"]["sha256"] != build_hash
            or evaluation["adopted"] is not False
            or evaluation["net_optimization_benefit_proved"] is not False
            or report["status"] != "completed"
            or report["result"]["evaluation_receipt"]["sha256"] != PINS["evaluation_receipt.json"][1]
            or report["result"]["candidate_artifact"]["sha256"] != image_hash
            or report["result"]["adopted"] is not False
            or any(evaluation[name] is not True or report["result"][name] is not True
                   for name in ("report_complete", "planned_workload_complete", "termination_confirmed"))):
        raise EvidenceMismatch("retained HIA proof/build/evaluation binding differs")
    for name, expected in (
            ("workflow/core_verify_result.json", {"core_admission", "behavior_equivalence"}),
            ("workflow/native_verify_result.json", {"encoding_check", "lowering_refinement"})):
        workflow = json.loads(data[name])
        result = workflow["response"]["result"]
        checks = result["checks"]
        if (workflow["complete"] is not True or workflow["response"]["status"] != "completed"
                or result["adopted"] is not False or len(checks) != len(expected)
                or {check["claim"] for check in checks} != expected):
            raise EvidenceMismatch(f"retained HIA verification is incomplete: {name}")
        for check in checks:
            subject = check["subject"]
            if (check["status"] != "proved" or check["execution_authority_granted"] is not False
                    or subject["candidate_core_sha256"] != core_hash
                    or (subject["kind"] == "native_artifact" and (
                        subject["native_artifact"]["sha256"] != image_hash
                        or subject["build_receipt"]["sha256"] != build_hash))):
                raise EvidenceMismatch(f"retained HIA verification subject differs: {name}")
    return data


def _validated(values):
    if any(type(value) is not int for value in values):
        raise ValueError("projected edit arguments require exact integers")
    weight, upper, positive, negative = values
    if not (0 <= weight <= upper <= LIMIT and 0 <= positive <= LIMIT and 0 <= negative <= LIMIT):
        raise ValueError("arguments outside the retained projected-edit domain")
    return values


class NativeProjectedEdit:
    """Synchronous local projection returning candidate integers only."""

    def __init__(self, directory=None):
        self._lock = threading.RLock()
        self._temporary = None
        self._library = None
        self._native = None
        self._handle = None
        self._closed = True
        self._native_calls = 0
        if (platform.system() != "Linux" or platform.machine() not in ("x86_64", "AMD64")
                or sys.byteorder != "little" or ctypes.sizeof(ctypes.c_void_p) != 8
                or ctypes.sizeof(ctypes.c_long) != 8):
            raise OSError("retained projected-edit ELF requires Linux x86-64 LP64")
        self._directory = (evidence_directory() if directory is None else Path(directory)).resolve()
        data = checked_evidence(self._directory)
        self._temporary = tempfile.TemporaryDirectory(prefix="hepta-projected-edit-")
        self._snapshot_path = Path(self._temporary.name) / "projected_edit.so"
        try:
            written = self._snapshot_path.write_bytes(data["native.so"])
            snapshot = self._snapshot_path.read_bytes()
            if (written != len(data["native.so"]) or snapshot != data["native.so"]
                    or hashlib.sha256(snapshot).hexdigest() != PINS["native.so"][1]):
                raise EvidenceMismatch("private ELF snapshot differs from checked bytes")
            self._snapshot_path.chmod(0o500)
            self._library = ctypes.CDLL(str(self._snapshot_path), mode=os.RTLD_NOW | os.RTLD_LOCAL)
            self._handle = self._library._handle
            self._native = getattr(self._library, FUNCTION)
            self._native.argtypes = [ctypes.c_uint64] * 4
            self._native.restype = ctypes.c_uint64
            self._closed = False
        except BaseException:
            self.close()
            raise

    @property
    def native_calls(self):
        return self._native_calls

    @property
    def closed(self):
        return self._closed

    def _require_open(self):
        if self._closed:
            raise RuntimeError("native projected-edit consumer is closed")

    def _recheck(self):
        # The loaded image stays the checked private snapshot. Rechecking also
        # fails closed when retained on-disk evidence changes between calls.
        try:
            _read_pinned(self._directory)
        except EvidenceMismatch:
            self.close()
            raise

    def _invoke(self, values):
        try:
            result = int(self._native(*values))
        except BaseException:
            self.close()
            raise
        self._native_calls += 1
        if not 0 <= result <= values[1]:
            self.close()
            raise ArithmeticError("native projected edit returned outside its proved range")
        return result

    def project(self, weight, upper, positive, negative):
        with self._lock:
            self._require_open()
            values = _validated((weight, upper, positive, negative))
            self._recheck()
            return self._invoke(values)

    def project_many(self, updates):
        """Validate the complete list/tuple before FFI; return an immutable tuple."""
        with self._lock:
            self._require_open()
            if type(updates) not in (list, tuple):
                raise ValueError("candidate batch must be a list or tuple of four-integer rows")
            rows = []
            for row in updates:
                if type(row) not in (list, tuple) or len(row) != 4:
                    raise ValueError("each candidate row must contain four integers")
                rows.append(_validated(tuple(row)))
            self._recheck()
            return tuple(self._invoke(row) for row in rows)

    def close(self):
        with self._lock:
            self._closed = True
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
            self._require_open()
            return self

    def __exit__(self, *_):
        self.close()

    def describe(self):
        with self._lock:
            return {
                "function": FUNCTION, "native_calls": self._native_calls, "closed": self._closed,
                "pins": {name: {"bytes": size, "sha256": digest} for name, (size, digest) in PINS.items()},
                "native_scope": "bounded scalar projection only",
                "python_scope": "exact-int/domain/evidence validation, snapshot loading and FFI",
                "retained_required_claims": ["core_admission", "behavior_equivalence",
                                              "encoding_check", "lowering_refinement"],
                "new_hia_verification_run": False, "python_numeric_fallback": False,
                "candidate_only": True, "live_owner_modified": False,
                "adoption_authority_granted": False, "rsi_completion_claimed": False,
            }
