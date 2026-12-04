"""One frozen descriptive probe; historical data, no fit or candidate selection."""
import os
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
import resource
resource.setrlimit(resource.RLIMIT_CPU, (29, 30))
import ctypes
import hashlib
import io
import json
import platform
from pathlib import Path
import struct
import subprocess
import sys
import time
import zipfile
from datetime import datetime, timezone

START_CPU = time.process_time()
START_WALL = time.perf_counter()
import numpy as np
import scipy
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
SOURCE = Path("/workspace/scratch/119312d02645/neuron_audit")
ARCHIVE_PIN = "1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64"
FIXED = {
    "original": ("hcsn-pen-phase-v1.bin", "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"),
    "ridge": ("candidates/ridge_17.bin", "3ed3db2c13fecc2cb29584bbbdde982abca75457593eb5942a1b09c920953411"),
    "ce": ("candidates/ce_lbfgs_17.bin", "62da56b145c3502626cee28bf259aec90a75945262bf28f33143c71c2ce48335"),
    "lda": ("lda_followup_20261204/run/candidates/lda_17.bin", "50a6a076fd5fe97d628f04cae6d4979fb476fdac711bc3888f6a0ddfc887cfa3"),
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def map_split(archive, suffix):
    normalized_bytes = archive.read(f"pendigits.{suffix}")
    normalized = np.loadtxt(io.BytesIO(normalized_bytes), delimiter=",", dtype=np.uint8)
    compressed = archive.read(f"pendigits-orig.{suffix}.Z")
    original = subprocess.run(["gzip", "-cd"], input=compressed, capture_output=True, check=True).stdout
    paths, comments, current = [], [], None
    for line in original.decode("ascii").splitlines():
        if line.startswith(".SEGMENT"):
            if current is not None:
                paths.append(np.asarray(current, dtype=np.float64))
            current = []
        elif line.startswith(".COMMENT"):
            comments.append(tuple(map(int, line.split()[1:])))
        elif current is not None and line.strip() and not line.startswith("."):
            current.append(tuple(map(float, line.split())))
    paths.append(np.asarray(current, dtype=np.float64))
    comments = np.asarray(comments, dtype=np.int64)
    assert len(paths) == len(comments) == len(normalized)
    assert comments.shape[1] == 3 and np.array_equal(comments[:, 0], normalized[:, 16])
    assert len(set(map(tuple, comments[:, 1:]))) == len(comments)
    reconstructed = []
    for points in paths:
        distances = np.r_[0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
        assert distances[-1] > 0
        positions = np.linspace(0, distances[-1], 8)
        sampled = np.floor(np.column_stack([np.interp(positions, distances, points[:, j]) for j in range(2)]))
        span = sampled.max(0) - sampled.min(0)
        reconstructed.append(np.rint(100 * (sampled - sampled.min(0)) / np.maximum(span, 1e-100)).ravel())
    reconstructed = np.asarray(reconstructed)
    delta = np.abs(reconstructed - normalized[:, :16])
    assert np.max(delta) <= 1
    matches = cKDTree(normalized[:, :16]).query_ball_point(reconstructed, 1, p=np.inf)
    assert all(match == [i] for i, match in enumerate(matches))
    groups, counts = np.unique(comments[:, 1], return_counts=True)
    mapping = [{"row": i, "label": int(c[0]), "source_group_token": int(c[1]), "sample_token": int(c[2])}
               for i, c in enumerate(comments)]
    evidence = {
        "rows": len(normalized), "group_counts": dict(zip(map(str, groups), map(int, counts))),
        "normalized_member_sha256": digest(normalized_bytes), "original_compressed_sha256": digest(compressed),
        "original_decompressed_sha256": digest(original), "labels_equal": True,
        "unique_group_sample_pairs": len(comments), "unique_coordinate_matches": len(matches),
        "exact_coordinate_rows": int(np.sum(np.all(delta == 0, axis=1))),
        "maximum_coordinate_deviation": float(delta.max()),
        "coordinate_deviations": [{"row": int(i), "coordinate_indices": np.flatnonzero(delta[i]).tolist(),
                                    "reconstructed": reconstructed[i].astype(int).tolist(),
                                    "provided": normalized[i, :16].astype(int).tolist()}
                                   for i in np.flatnonzero(np.any(delta != 0, axis=1))],
        "sample_token_range": [int(comments[:, 2].min()), int(comments[:, 2].max())],
    }
    return normalized, comments[:, 1], mapping, evidence


def forward(lib, rows, blob):
    values = np.frombuffer(blob, "<f4", offset=8).copy()
    inputs = np.ascontiguousarray(rows[:, :16], dtype=np.uint8)
    features = np.empty((len(rows), 48), dtype=np.float32)
    logits = np.empty((len(rows), 10), dtype=np.float32)
    spikes = np.empty(len(rows), dtype=np.uint16)
    lib.pen_forward(values.ctypes.data, inputs.ctypes.data, len(rows), features.ctypes.data,
                    logits.ctypes.data, spikes.ctypes.data)
    assert np.all(np.isfinite(logits))
    return features, logits, spikes


def summarize(logits, labels, groups):
    scores = logits.astype(np.float64)
    shifted = scores - scores.max(1, keepdims=True)
    exponentials = np.exp(shifted)
    probabilities = exponentials / exponentials.sum(1, keepdims=True)
    nll = np.log(exponentials.sum(1)) - shifted[np.arange(len(labels)), labels]
    brier = np.sum((probabilities - np.eye(10)[labels]) ** 2, axis=1)
    correct = scores.argmax(1) == labels
    def part(mask):
        return {"rows": int(mask.sum()), "correct": int(correct[mask].sum()),
                "accuracy": float(correct[mask].mean()), "nll": float(nll[mask].mean()),
                "brier": float(brier[mask].mean())}
    return {"pooled": part(np.ones(len(labels), dtype=bool)),
            "groups": {str(g): part(groups == g) for g in sorted(set(groups))}}, correct


def compare(reference, candidate, groups):
    rows = []
    for group in sorted(set(groups)):
        mask = groups == group
        fixed = int((~reference[mask] & candidate[mask]).sum())
        broken = int((reference[mask] & ~candidate[mask]).sum())
        rows.append({"source_group_token": int(group), "rows": int(mask.sum()), "fixed": fixed,
                     "broken": broken, "net_correct": fixed - broken,
                     "accuracy_delta": (fixed - broken) / int(mask.sum())})
    deltas = np.asarray([row["accuracy_delta"] for row in rows])
    counts = np.asarray([row["rows"] for row in rows])
    nets = np.asarray([row["net_correct"] for row in rows])
    worst = min(rows, key=lambda row: (row["accuracy_delta"], row["source_group_token"]))
    replication = []
    for copies in (10, 100):
        weights = np.ones(len(rows), dtype=np.int64)
        weights[[row["source_group_token"] == worst["source_group_token"] for row in rows]] = copies
        replication.append({"worst_group_copies": copies, "selected_group": worst["source_group_token"],
                            "apparent_rows": int(weights @ counts), "distinct_rows": len(reference),
                            "pooled_accuracy_delta": float((weights @ nets) / (weights @ counts)),
                            "equal_group_accuracy_delta": float(deltas.mean())})
    return {"groups": rows, "pooled_accuracy_delta": float(nets.sum() / counts.sum()),
            "equal_group_accuracy_delta": float(deltas.mean()), "worst_group": worst,
            "median_group_accuracy_delta": float(np.median(deltas)),
            "improving_groups": int((deltas > 0).sum()), "tied_groups": int((deltas == 0).sum()),
            "regressing_groups": int((deltas < 0).sum()),
            "uniform_tenfold_replication_pooled_delta": float((10 * nets.sum()) / (10 * counts.sum())),
            "worst_group_replication_sensitivity": replication}


def main():
    started_utc = datetime.now(timezone.utc).isoformat()
    plan = (HERE / "PLAN.md").read_bytes()
    write_json(HERE / "plan_lock.json", {"started_utc": started_utc, "plan_sha256": digest(plan),
                                        "script_sha256": digest(Path(__file__).read_bytes())})
    archive_bytes = (SOURCE / "pendigits.zip").read_bytes()
    assert digest(archive_bytes) == ARCHIVE_PIN
    blobs = {name: (SOURCE / relative).read_bytes() for name, (relative, _) in FIXED.items()}
    for name, blob in blobs.items():
        assert len(blob) == 10664 and digest(blob) == FIXED[name][1]
        assert blob[:8704] == blobs["original"][:8704]
    lib = ctypes.CDLL(str(SOURCE / "pen_scalar.so"))
    lib.pen_forward.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int,
                               ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    lib.pen_forward.restype = None
    results, mappings, cohort_sets = {}, {}, {}
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        for split, suffix in (("train", "tra"), ("historical_test", "tes")):
            rows, groups, mapping, evidence = map_split(archive, suffix)
            cohort_sets[split] = set(map(int, groups))
            mappings[split] = mapping
            metrics, correctness, baseline_features = {}, {}, None
            for name, blob in blobs.items():
                features, logits, spikes = forward(lib, rows, blob)
                if baseline_features is None:
                    baseline_features = features
                assert np.array_equal(features.view(np.uint32), baseline_features.view(np.uint32))
                if split == "historical_test" and name == "original":
                    packet = b"PENLOG01" + struct.pack("<I", len(rows))
                    packet += b"".join(struct.pack("<BH10f", int(np.argmax(s)), int(z), *s)
                                       for s, z in zip(logits, spikes))
                    evidence["original_scalar_output_sha256"] = digest(packet)
                    assert digest(packet) == "cd6ae86eb645f766f369b1eb0ea675a6e3c1f9cf17de91e94b55662ff7096abb"
                metrics[name], correctness[name] = summarize(logits, rows[:, 16], groups)
            comparisons = {f"{name}_vs_{ref}": compare(correctness[ref], correctness[name], groups)
                           for ref in ("original", "ce") for name in blobs if name != ref}
            results[split] = {"mapping_evidence": evidence, "metrics": metrics, "comparisons": comparisons}
    results["scope"] = {"fresh_test": False, "fitting_performed": False, "source_group_to_writer": "inference, not documented field semantics",
                        "identity_scope": "(archive split, raw COMMENT group token)",
                        "raw_tokens_reused_across_splits": sorted(cohort_sets["train"] & cohort_sets["historical_test"]),
                        "writer_cohorts_distinct_according_to_archive_names": True,
                        "replication_is_fixed_prediction_reweighting": True}
    write_json(HERE / "source_mapping.json", mappings)
    write_json(HERE / "results.json", results)
    files = {"source/" + relative: SOURCE / relative for relative in
             ["pendigits.zip", "pen_scalar.c", "pen_scalar.so"] + [v[0] for v in FIXED.values()]}
    files.update({name: HERE / name for name in ("PLAN.md", "probe.py", "plan_lock.json", "source_mapping.json", "results.json")})
    files.update({"attempt_1/" + name: HERE / "attempt_1" / name
                  for name in ("PLAN.md", "probe.py", "plan_lock.json", "failure.json")})
    manifest = {"started_utc": started_utc, "files": {name: {"sha256": digest(path.read_bytes()), "bytes": path.stat().st_size}
                for name, path in files.items()}, "runtime": {"python": sys.version, "numpy": np.__version__,
                "scipy": scipy.__version__, "platform": platform.platform()},
                "cost": {"process_cpu_seconds": time.process_time() - START_CPU,
                         "child_cpu_seconds": resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime + resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
                         "elapsed_wall_seconds": time.perf_counter() - START_WALL,
                         "scope": "imports, mapping, eight complete forwards, metrics and result writes; excludes interpreter startup, final manifest write and research"}}
    write_json(HERE / "MANIFEST.json", manifest)
    print(json.dumps({"completed": True, "results_sha256": digest((HERE / "results.json").read_bytes()), "cost": manifest["cost"]}))


if __name__ == "__main__":
    main()
