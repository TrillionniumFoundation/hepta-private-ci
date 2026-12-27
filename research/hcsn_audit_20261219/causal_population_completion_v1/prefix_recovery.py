"""Exact reuse of seven immutable calls from the failed original qualification.
No producer import, model invocation, solver, fallback execution, or file mutation.
"""
import copy
import hashlib
import json
from pathlib import Path
import struct
import numpy as np

MANIFEST_SHA256 = "0ea43e9012e197c5f974ea4d1ece62e8a5e130be53efb5f0c17151482961e735"
ORIGINAL_ARCHIVE_SHA256 = "91f976b297dca473de220af24df3c3efe74e3f8749ea474318c621d1bd7316b3"
ORIGINAL_RESULTS_COMMIT = "a71e569750b7187dbed48ccd430413554cdc5939"
NAMES = ("base", "full_adjoint", "omitted_feedback_adjoint",
         "fd_channels_0_plus", "fd_channels_0_minus",
         "fd_channels_1_plus", "fd_channels_1_minus")


class RecoveryError(ValueError):
    pass


def _identity(path, relative):
    if path.is_symlink() or not path.is_file():
        raise RecoveryError("Missing or nonregular prefix member: " + relative)
    raw = path.read_bytes()
    return {"file": relative, "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest()}


def _equal(actual, expected, location="input"):
    """Match the original Records.save serialization, with exact array bytes."""
    if isinstance(actual, np.generic):
        actual = actual.item()
    if isinstance(expected, np.ndarray):
        if not isinstance(actual, np.ndarray):
            raise RecoveryError(location + ": array type differs")
        if (actual.shape != expected.shape or actual.dtype != expected.dtype
                or actual.dtype.str != expected.dtype.str
                or np.ascontiguousarray(actual).tobytes() != np.ascontiguousarray(expected).tobytes()):
            raise RecoveryError(location + ": array shape, dtype, or bytes differ")
    elif isinstance(expected, dict):
        if not isinstance(actual, dict) or set(actual) != set(expected):
            raise RecoveryError(location + ": dictionary keys differ")
        for key in expected:
            _equal(actual[key], expected[key], location + "/" + str(key))
    elif isinstance(expected, list):
        # The original serializer stores both list and tuple as JSON lists.
        if not isinstance(actual, (list, tuple)) or len(actual) != len(expected):
            raise RecoveryError(location + ": sequence differs")
        for index, (left, right) in enumerate(zip(actual, expected)):
            _equal(left, right, location + "/" + str(index))
    elif isinstance(expected, float):
        if type(actual) is not float or struct.pack(">d", actual) != struct.pack(">d", expected):
            raise RecoveryError(location + ": float type or binary64 value differs")
    elif expected is None:
        if actual is not None:
            raise RecoveryError(location + ": null value differs")
    elif type(actual) is not type(expected) or actual != expected:
        raise RecoveryError(location + ": scalar type or value differs")


class Recovery:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self._manifest_path = self.root / "ORIGINAL_PREFIX_MEMBERS.json"
        raw = self._manifest_path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA256:
            raise RecoveryError("Original-prefix manifest SHA256 differs")
        self._manifest = json.loads(raw)
        if (self._manifest.get("original_archive_sha256") != ORIGINAL_ARCHIVE_SHA256
                or self._manifest.get("original_results_commit") != ORIGINAL_RESULTS_COMMIT
                or self._manifest.get("names") != list(NAMES)
                or self._manifest.get("original_qualification_passed") is not False):
            raise RecoveryError("Prefix provenance or original failed status differs")
        required = {"recovered_prefix/" + name + "_" + phase + "." + extension
                    for name in NAMES for phase in ("input", "output")
                    for extension in ("json", "npz")}
        rows = self._manifest.get("files", [])
        if (len(rows) != len(required)
                or {row.get("file") for row in rows} != required
                or any(set(row) != {"file", "bytes", "sha256"} for row in rows)):
            raise RecoveryError("Prefix manifest does not cover the exact 28 original members")
        self._used = []
        self._used_set = set()
        self.verify()

    @property
    def manifest(self):
        return copy.deepcopy(self._manifest)

    @property
    def used(self):
        return list(self._used)

    def contains(self, name):
        return isinstance(name, str) and name in NAMES

    def verify(self):
        raw = self._manifest_path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA256:
            raise RecoveryError("Original-prefix manifest changed")
        rows = []
        for expected in self._manifest["files"]:
            observed = _identity(self.root / expected["file"], expected["file"])
            if observed != expected:
                raise RecoveryError("Original-prefix member identity differs: " + expected["file"])
            rows.append(observed)
        return rows

    def _record(self, name):
        prefix = self.root / "recovered_prefix" / name
        metadata = json.loads(prefix.with_suffix(".json").read_text())
        with np.load(prefix.with_suffix(".npz"), allow_pickle=False) as archive:
            arrays = {key: archive[key].copy() for key in archive.files}
        for key, value in arrays.items():
            if value.dtype.kind == "O":
                raise RecoveryError("Object array in original record: " + key)
            if value.dtype.kind in "biufc" and not np.isfinite(value).all():
                raise RecoveryError("Nonfinite original numeric array: " + key)
        used = []
        def decode(value):
            if isinstance(value, dict) and set(value) == {"npz_key", "shape", "dtype"}:
                key = value["npz_key"]
                if key not in arrays:
                    raise RecoveryError("Original metadata references an absent array")
                array = arrays[key]
                if list(array.shape) != value["shape"] or array.dtype.str != value["dtype"]:
                    raise RecoveryError("Original metadata array shape or dtype differs")
                used.append(key)
                return array
            if isinstance(value, dict):
                return {key: decode(item) for key, item in value.items()}
            if isinstance(value, list):
                return [decode(item) for item in value]
            return value
        result = decode(metadata)
        if len(used) != len(set(used)) or set(used) != set(arrays):
            raise RecoveryError("Original metadata does not bind each array exactly once")
        return result

    def recover(self, name, persisted_inputs):
        if not self.contains(name):
            raise RecoveryError("Call is not in the immutable completed prefix")
        if name in self._used_set:
            raise RecoveryError("Repeated recovery is forbidden: " + name)
        self.verify()
        original_inputs = self._record(name + "_input")
        _equal(persisted_inputs, original_inputs)
        original_output = self._record(name + "_output")
        self._used.append(name)
        self._used_set.add(name)
        return original_output

