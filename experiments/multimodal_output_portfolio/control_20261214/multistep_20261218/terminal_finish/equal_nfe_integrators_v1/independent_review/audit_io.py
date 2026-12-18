"""Read-only artifact admission and append-only independent audit records."""
import hashlib
import io
import json
import math
import os
from pathlib import Path
import zipfile

import numpy as np


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checked(path, digest, size=None):
    path = Path(path)
    if path.stat().st_size > 134217728:
        raise ValueError("Input exceeds the registered 128 MiB read bound")
    data = path.read_bytes()
    if sha(data) != digest or (size is not None and len(data) != size):
        raise ValueError("Frozen input identity differs: " + str(path))
    return data


def npz(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        members = archive.infolist()
        if (len(members) > 1000 or len({x.filename for x in members}) != len(members)
                or sum(x.file_size for x in members) > 67108864
                or any(not x.filename.endswith(".npy") or x.flag_bits & 1 for x in members)):
            raise ValueError("NPZ count, type, uniqueness or expanded-size bound")
    with np.load(io.BytesIO(data), allow_pickle=False) as archive:
        arrays = {key: archive[key].copy() for key in archive.files}
    if any(a.dtype.kind not in "buif" or a.dtype.hasobject for a in arrays.values()):
        raise ValueError("Numeric NPZ arrays required")
    return arrays


def tree_error(actual, expected):
    if isinstance(expected, np.ndarray):
        a, b = np.asarray(actual), expected
        if a.shape != b.shape or a.dtype != b.dtype:
            return False, 0.0
        if b.dtype.kind in "bui":
            return bool(np.array_equal(a, b)), 0.0
        if (not np.array_equal(np.isnan(a), np.isnan(b))
                or np.isinf(a).any() or np.isinf(b).any()):
            return False, 0.0
        valid = np.isfinite(a) & np.isfinite(b)
        return True, float(np.max(np.abs(a[valid] - b[valid]))) if valid.any() else 0.0
    if isinstance(expected, dict):
        if not isinstance(actual, dict) or set(actual) != set(expected):
            return False, 0.0
        parts = [tree_error(actual[key], value) for key, value in expected.items()]
    elif isinstance(expected, (list, tuple)):
        if not isinstance(actual, (list, tuple)) or len(actual) != len(expected):
            return False, 0.0
        parts = [tree_error(a, b) for a, b in zip(actual, expected, strict=True)]
    elif expected is None or isinstance(expected, (str, bool, int)):
        return type(actual) is type(expected) and actual == expected, 0.0
    elif isinstance(expected, float):
        if isinstance(actual, bool) or not isinstance(actual, (float, int)):
            return False, 0.0
        if math.isnan(expected):
            return math.isnan(actual), 0.0
        if not math.isfinite(actual) or not math.isfinite(expected):
            return False, 0.0
        return True, abs(actual - expected)
    else:
        raise TypeError("Unsupported independent comparison type")
    return all(p[0] for p in parts), max((p[1] for p in parts), default=0.0)


class Recorder:
    def __init__(self, output, tolerance):
        self.path = output / "CASES.jsonl"
        self.path.open("x").close()
        self.tolerance = tolerance
        self.rows = []

    def check(self, category, identifier, passed, error=0.0):
        row = {"category": category, "case": identifier,
               "passed": bool(passed), "absolute_error": error}
        self.rows.append(row)
        with self.path.open("a") as stream:
            stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())

    def compare(self, category, identifier, actual, expected):
        valid, error = tree_error(actual, expected)
        self.check(category, identifier, valid and error <= self.tolerance, error)


def load_inputs(args, protocol):
    manifest_bytes = checked(args.results / "artifact-manifest.json", args.manifest_sha256)
    source_bytes = checked(args.source_binding, args.source_binding_sha256)
    manifest, source = json.loads(manifest_bytes), json.loads(source_bytes)
    expected = {"RESULT.json", "PROGRESS.json", "MODEL_BINDING.json",
                "EXECUTED_LEDGER.json", "OUTPUTS.npz", "TRAJECTORIES.npz"}
    if (manifest["complete"] is not True or len(manifest["files"]) != len(expected)
            or {row["path"] for row in manifest["files"]} != expected):
        raise ValueError("Exactly the six complete generated result artifacts are required")
    data = {row["path"]: checked(args.results / row["path"], row["sha256"], row["bytes"])
            for row in manifest["files"]}
    if source["source_commit"] != protocol["generation_source_commit"]:
        raise ValueError("Generation source commit differs")
    if set(source["source_files"]) != set(protocol["generation_sources"]):
        raise ValueError("Generation source receipt file set differs")
    for name, identity in protocol["generation_sources"].items():
        if any(source["source_files"][name][key] != value for key, value in identity.items()):
            raise ValueError("Generation source receipt identity differs: " + name)
    original = {name: checked(args.original_root / name, digest)
                for name, digest in protocol["original_files"].items()}
    finish = npz(checked(args.finish_outputs, protocol["finish_outputs_sha256"]))
    prefix_bytes = checked(args.prefix_bundle, protocol["prefix_bundle_sha256"])
    with zipfile.ZipFile(io.BytesIO(prefix_bytes)) as archive:
        members = archive.infolist()
        if (len({x.filename for x in members}) != len(members)
                or sum(x.file_size for x in members) > 134217728):
            raise ValueError("Prefix archive uniqueness/size differs")
        prefix = {name: json.loads(archive.read(name)) for name in (
            "results/RESULT.json", "results/MODEL_BINDING.json",
            "results/EXECUTED_LEDGER.json", "sources/PROTOCOL.json")}
    result = json.loads(data["RESULT.json"])
    if result["complete"] is not True or result["failures"]:
        raise ValueError("Complete successful generated results required for this reader")
    return {
        "result": result, "ledger": json.loads(data["EXECUTED_LEDGER.json"]),
        "binding": json.loads(data["MODEL_BINDING.json"]),
        "progress": json.loads(data["PROGRESS.json"]), "prefix": prefix,
        "outputs": npz(data["OUTPUTS.npz"]), "trajectories": npz(data["TRAJECTORIES.npz"]),
        "inputs": npz(original["inputs.npz"]), "noises": npz(original["noises.npz"]),
        "old_outputs": npz(original["outputs.npz"]), "finish_outputs": finish,
        "input_binding": {
            "generation_source_commit": source["source_commit"],
            "artifact_manifest_sha256": sha(manifest_bytes),
            "source_binding_sha256": sha(source_bytes),
            "artifacts": manifest["files"], "original_files": protocol["original_files"],
            "prefix_bundle_sha256": sha(prefix_bytes),
            "finish_outputs_sha256": protocol["finish_outputs_sha256"],
        },
    }
