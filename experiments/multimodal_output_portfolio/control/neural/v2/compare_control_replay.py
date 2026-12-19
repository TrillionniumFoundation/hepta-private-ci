#!/usr/bin/env python3
"""Compare the recovered 36-file v2 prefix with its complete transport replay."""
import argparse
import gzip
import hashlib
import json
import traceback
from collections.abc import Mapping
from pathlib import Path

import numpy as np
from checkpoint_numpy import load_checkpoint

EXPECTED_RESULT = "457e990f38d91118b4a546a53080439dfe3d7fb6876c4c4484ec20a8494f7365"
EXPECTED_MANIFEST = "e6aac12e0ef8afef95ed52dba046281960d365ed1b812d7c1e74b4a08a45187c"
EXPECTED_READER = "b11c5ec8aa07394701d46e9b9c85c5f302f0b70ed5ab5c440fa4276c6f0db5f5"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def raw_hash(array):
    return hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def finite_json(value):
    value = float(value)
    if np.isnan(value):
        return "nan"
    if np.isposinf(value):
        return "infinity"
    if np.isneginf(value):
        return "-infinity"
    return value


def compare_array(left, right):
    left, right = np.asarray(left), np.asarray(right)
    row = {"original_shape": list(left.shape), "replay_shape": list(right.shape),
           "original_dtype": left.dtype.str, "replay_dtype": right.dtype.str,
           "original_raw_sha256": raw_hash(left), "replay_raw_sha256": raw_hash(right),
           "same_shape": left.shape == right.shape, "same_dtype": left.dtype == right.dtype}
    row["raw_bytes_equal"] = bool(row["same_shape"] and row["same_dtype"] and
                                 row["original_raw_sha256"] == row["replay_raw_sha256"])
    if not row["same_shape"]:
        row.update(values_equal=False, unequal_entries=None, maximum_absolute_difference=None)
        return row
    equal = left == right
    if left.dtype.kind == "f" and right.dtype.kind == "f":
        equal |= np.isnan(left) & np.isnan(right)
    changed = ~equal
    row["values_equal"] = bool(equal.all())
    row["unequal_entries"] = int(changed.sum())
    row["first_unequal_indices"] = np.argwhere(changed)[:16].tolist()
    if left.dtype.kind in "biuf" and right.dtype.kind in "biuf":
        a, b = left.astype("float64"), right.astype("float64")
        finite = np.isfinite(a) & np.isfinite(b)
        error = b[finite] - a[finite]
        row.update(finite_paired_entries=int(finite.sum()),
                   original_nonfinite_entries=int((~np.isfinite(a)).sum()),
                   replay_nonfinite_entries=int((~np.isfinite(b)).sum()),
                   maximum_absolute_difference=finite_json(np.abs(error).max(initial=0)),
                   mean_signed_difference=finite_json(error.mean()) if len(error) else None,
                   sum_squared_difference=finite_json(np.square(error).sum()))
    else:
        row["maximum_absolute_difference"] = None
    return row


def self_witness():
    x = np.array([0., 1.], dtype="float32")
    y = x.copy()
    y[1] = np.nextafter(y[1], np.float32(2.))
    assert compare_array(x, x)["raw_bytes_equal"]
    assert compare_array(x, y)["unequal_entries"] == 1
    assert compare_array(x, y)["maximum_absolute_difference"] == 2 ** -23
    signed = compare_array(np.array([0.]), np.array([-0.]))
    assert signed["values_equal"] and not signed["raw_bytes_equal"]
    assert compare_array(np.array([True]), np.array([False]))["unequal_entries"] == 1
    assert not compare_array(x, x.reshape(1, 2))["same_shape"]
    return {"exact": True, "one_float32_ulp": True, "signed_zero": True,
            "boolean_change": True, "shape_change": True}


def recurse(left, right, path, rows, differences):
    if isinstance(left, np.ndarray) and isinstance(right, np.ndarray):
        row = compare_array(left, right)
        row["path"] = path
        rows.append(row)
        if not row["raw_bytes_equal"]:
            key = "difference_" + str(len(differences) // 2)
            row["difference_archive_keys"] = [key + "_original", key + "_replay"]
            differences[key + "_original"] = left
            differences[key + "_replay"] = right
        return
    if isinstance(left, Mapping) and isinstance(right, Mapping):
        if set(left) != set(right):
            rows.append({"path": path, "metadata_equal": False,
                         "original_keys": sorted(map(str, left)), "replay_keys": sorted(map(str, right))})
        for key in sorted(set(left) & set(right), key=str):
            recurse(left[key], right[key], path + "/" + str(key), rows, differences)
        return
    if isinstance(left, (tuple, list)) and isinstance(right, (tuple, list)):
        if type(left) is not type(right) or len(left) != len(right):
            rows.append({"path": path, "metadata_equal": False,
                         "original_type": type(left).__name__, "replay_type": type(right).__name__,
                         "original_length": len(left), "replay_length": len(right)})
        for i, (a, b) in enumerate(zip(left, right)):
            recurse(a, b, path + "/" + str(i), rows, differences)
        return
    if not isinstance(left, (str, int, float, bool, type(None))) or not isinstance(right, (str, int, float, bool, type(None))):
        raise TypeError("Unsupported checkpoint metadata at " + path)
    rows.append({"path": path, "metadata_equal": type(left) is type(right) and left == right,
                 "original": left, "replay": right})


def compare(args):
    original, replay = Path(args.original), Path(args.replay)
    reader = Path(__file__).with_name("checkpoint_numpy.py")
    if sha(reader) != EXPECTED_READER:
        raise AssertionError("checkpoint reader source mismatch")
    manifest = replay / "artifact-manifest.json"
    if sha(replay / "result.json") != EXPECTED_RESULT or sha(manifest) != EXPECTED_MANIFEST:
        raise AssertionError("complete replay identity mismatch")
    members = json.loads(manifest.read_text())["files"]
    if len(members) != 61 or len({row["path"] for row in members}) != 61:
        raise AssertionError("complete replay manifest coverage mismatch")
    bound = {}
    for row in members:
        name = row["path"]
        if Path(name).name != name:
            raise AssertionError("unexpected manifest nesting")
        p = replay / name
        if p.stat().st_size != row["bytes"] or sha(p) != row["sha256"]:
            raise AssertionError("complete replay member mismatch: " + name)
        bound[name] = row
    pt, npz = sorted(original.glob("*.pt")), sorted(original.glob("*.npz"))
    if len(pt) != 12 or len(npz) != 24 or (original / "result.json").exists():
        raise AssertionError("recovered prefix scope changed; expected 12 controllers, 24 evidence archives, no result")
    rows, differences = [], {}
    for path in pt + npz:
        name = path.name
        if name not in bound:
            raise AssertionError("recovered member absent from complete replay: " + name)
        peer = replay / name
        row = {"file": name, "original_bytes": path.stat().st_size, "replay_bytes": peer.stat().st_size,
               "original_sha256": sha(path), "replay_sha256": sha(peer), "entries": []}
        row["file_bytes_equal"] = row["original_sha256"] == row["replay_sha256"]
        if path.suffix == ".pt":
            left, right = load_checkpoint(path), load_checkpoint(peer)
        else:
            with np.load(path, allow_pickle=False) as archive:
                left = {key: archive[key] for key in archive.files}
            with np.load(peer, allow_pickle=False) as archive:
                right = {key: archive[key] for key in archive.files}
        recurse(left, right, name, row["entries"], differences)
        row["all_array_bytes_equal"] = all(e["raw_bytes_equal"] for e in row["entries"] if "raw_bytes_equal" in e)
        row["all_metadata_equal"] = all(e["metadata_equal"] for e in row["entries"] if "metadata_equal" in e)
        rows.append(row)
    arrays = [entry for row in rows for entry in row["entries"] if "raw_bytes_equal" in entry]
    metadata = [entry for row in rows for entry in row["entries"] if "metadata_equal" in entry]
    output = Path(args.output)
    difference_file = output.with_name(output.stem + "_differences.npz")
    np.savez_compressed(difference_file, **differences)
    return {"schema": "control-v2-recovered-prefix-replay-comparison-v1", "complete": True,
            "scope": "Only the 12 recovered controller checkpoints and 24 select/gate NPZ archives have original counterparts; no claim of replay equivalence for unrecovered original heldout files.",
            "original_directory": str(original), "replay_directory": str(replay),
            "complete_result_sha256": EXPECTED_RESULT, "complete_manifest_sha256": EXPECTED_MANIFEST,
            "analyzer_sha256": sha(__file__), "checkpoint_reader_sha256": sha(reader),
            "numpy": np.__version__, "self_witness": self_witness(),
            "totals": {"files": len(rows), "controller_files": len(pt), "evidence_files": len(npz),
                       "file_bytes_identical": sum(row["file_bytes_equal"] for row in rows),
                       "arrays": len(arrays), "arrays_bytes_identical": sum(e["raw_bytes_equal"] for e in arrays),
                       "arrays_values_identical": sum(e["values_equal"] for e in arrays),
                       "metadata_entries": len(metadata), "metadata_entries_identical": sum(e["metadata_equal"] for e in metadata),
                       "unequal_numeric_entries": sum(e["unequal_entries"] or 0 for e in arrays)},
            "all_recovered_files_byte_identical": all(row["file_bytes_equal"] for row in rows),
            "all_recovered_arrays_byte_identical": all(e["raw_bytes_equal"] for e in arrays),
            "all_recovered_metadata_equal": all(e["metadata_equal"] for e in metadata),
            "differences_archive": {"path": str(difference_file), "bytes": difference_file.stat().st_size,
                                    "sha256": sha(difference_file), "array_count": len(differences)},
            "files": rows,
            "limitations": ["The original result summary and original heldout archives were not recovered.",
                            "This checks paired persisted evidence, not unseen executions or cross-device determinism.",
                            "File-byte identity is stronger than numerical equality; both are reported separately.",
                            "Any changed full arrays are preserved in the differences archive, with both originals and replays."]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("original", "replay", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    try:
        result = compare(args)
    except Exception as exc:
        result = {"complete": False, "failure": type(exc).__name__ + ": " + str(exc), "traceback": traceback.format_exc()}
    output = Path(args.output)
    text = json.dumps(result, indent=2, allow_nan=False) + "\n"
    output.write_text(text)
    output.with_suffix(output.suffix + ".gz").write_bytes(gzip.compress(text.encode(), mtime=0))
    print(json.dumps({key: result.get(key) for key in ("complete", "totals", "all_recovered_files_byte_identical",
                      "all_recovered_arrays_byte_identical", "all_recovered_metadata_equal", "failure")}))
    raise SystemExit(0 if result["complete"] else 4)
