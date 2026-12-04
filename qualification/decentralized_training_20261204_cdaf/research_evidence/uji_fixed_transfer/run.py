"""Frozen public external transfer evaluation; no training or selection."""
import os
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
import sys
sys.dont_write_bytecode = True
import resource
resource.setrlimit(resource.RLIMIT_CPU, (19, 20))
import ctypes
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import platform
import re
import time
import urllib.request
import zipfile

START_CPU = time.process_time()
START_WALL = time.perf_counter()
import numpy as np
from preprocess import transform_paths
from fixed_helpers import forward, summarize, compare

HERE = Path(__file__).resolve().parent
SOURCE = Path("/workspace/scratch/119312d02645/neuron_audit")
URL = "https://archive.ics.uci.edu/static/public/160/uji%2Bpen%2Bcharacters.zip"
FIXED = {
    "original": ("hcsn-pen-phase-v1.bin", "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"),
    "ridge": ("candidates/ridge_17.bin", "3ed3db2c13fecc2cb29584bbbdde982abca75457593eb5942a1b09c920953411"),
    "ce": ("candidates/ce_lbfgs_17.bin", "62da56b145c3502626cee28bf259aec90a75945262bf28f33143c71c2ce48335"),
    "lda": ("lda_followup_20261204/run/candidates/lda_17.bin", "50a6a076fd5fe97d628f04cae6d4979fb476fdac711bc3888f6a0ddfc887cfa3"),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(name, value):
    with (HERE / name).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def parse_writer(raw, writer):
    samples, character, points, pen_down = [], None, None, False
    for line in raw.decode("ascii").splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith(".SEGMENT"):
            assert not pen_down
            if character is not None:
                assert points
                samples.append((character, np.asarray(points, dtype=np.float64)))
            match = re.fullmatch(r'\.SEGMENT\b.*"([A-Za-z0-9])"\s*', line)
            assert match is not None, "Ambiguous segment character"
            character, points = match.group(1), []
        elif line == ".PEN_DOWN":
            assert character is not None and not pen_down
            pen_down = True
        elif line == ".PEN_UP":
            assert pen_down
            pen_down = False
        elif line.startswith("."):
            continue
        else:
            assert pen_down, "Coordinates outside a stroke"
            fields = line.split()
            assert len(fields) == 2
            pair = tuple(int(v) for v in fields)
            assert all(abs(v) <= 2**52 for v in pair)
            points.append(pair)
    assert not pen_down and character is not None and points
    samples.append((character, np.asarray(points, dtype=np.float64)))
    assert len(samples) == 124
    assert all(sum(char == c for char, _ in samples) == 2 for c in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
    selected = [(char, points, ordinal) for ordinal, (char, points) in enumerate(samples) if char in "0123456789"]
    assert len(selected) == 20
    return selected


def main():
    lock = json.loads((HERE / "LOCK.json").read_text())
    for relative, expected in lock["files"].items():
        assert sha((HERE / relative).read_bytes()) == expected, relative
    save("access_started.json", {"time_utc": datetime.now(timezone.utc).isoformat(),
                                "lock_sha256": sha((HERE / "LOCK.json").read_bytes()), "url": URL})
    blobs = {name: (SOURCE / relative).read_bytes() for name, (relative, _) in FIXED.items()}
    for name, blob in blobs.items():
        assert len(blob) == 10664 and sha(blob) == FIXED[name][1]
        assert blob[:8704] == blobs["original"][:8704]
    request = urllib.request.Request(URL, headers={"User-Agent": "Hepta-fixed-transfer-audit/1.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        assert response.status == 200
        archive_raw = response.read(1024 * 1024 + 1)
        resolved_url = response.url
    assert len(archive_raw) <= 1024 * 1024
    with (HERE / "uji.zip").open("xb") as stream:
        stream.write(archive_raw)
    acquisition = {"source_url": URL, "resolved_url": resolved_url, "zip_sha256": sha(archive_raw),
                   "zip_bytes": len(archive_raw), "members": {}}
    paths, labels, writers, identities = [], [], [], []
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
        assert sum(info.file_size for info in archive.infolist()) <= 4 * 1024 * 1024
        for writer in range(1, 12):
            basename = f"UJIpenchars-w{writer:02}"
            matches = [info for info in archive.infolist() if Path(info.filename).name == basename]
            assert len(matches) == 1
            member = matches[0]
            raw = archive.read(member)
            acquisition["members"][basename] = {"zip_member": member.filename, "sha256": sha(raw), "bytes": len(raw)}
            for character, points, ordinal in parse_writer(raw, writer):
                paths.append(points)
                labels.append(int(character))
                writers.append(writer)
                identities.append({"dataset_id": 160, "writer_file": basename, "segment_ordinal": ordinal,
                                   "character": character, "points": len(points)})
    assert len(paths) == 220
    save("acquisition.json", acquisition)
    labels, writers = np.asarray(labels, dtype=np.uint8), np.asarray(writers, dtype=np.int64)
    lib = ctypes.CDLL(str(SOURCE / "pen_scalar.so"))
    lib.pen_forward.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int,
                               ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    lib.pen_forward.restype = None
    results, arrays = {}, {"labels": labels, "writers": writers}
    for orientation in ("as_stored", "y_reflected"):
        oriented = [p.copy() for p in paths]
        if orientation == "y_reflected":
            for points in oriented:
                points[:, 1] *= -1
        transformed = transform_paths(oriented)
        assert transformed.shape == (220, 16) and np.all(np.isfinite(transformed))
        assert np.all((transformed >= 0) & (transformed <= 100))
        rows = np.column_stack([transformed, labels]).astype(np.uint8)
        arrays[orientation + "_inputs"] = rows[:, :16]
        metrics, correctness, baseline_features = {}, {}, None
        for name, blob in blobs.items():
            features, logits, spikes = forward(lib, rows, blob)
            if baseline_features is None:
                baseline_features = features
            assert np.array_equal(features.view(np.uint32), baseline_features.view(np.uint32))
            metrics[name], correctness[name] = summarize(logits, labels, writers)
            arrays[orientation + "_" + name + "_logits"] = logits
        comparisons = {f"{name}_vs_{ref}": compare(correctness[ref], correctness[name], writers)
                       for ref in ("original", "ce") for name in blobs if name != ref}
        # Replication stress tests belong to the historical diagnostic, not this external protocol.
        for comparison in comparisons.values():
            comparison.pop("worst_group_replication_sensitivity")
            comparison.pop("uniform_tenfold_replication_pooled_delta")
        results[orientation] = {"metrics": metrics, "comparisons": comparisons,
                                "transformed_inputs_sha256": sha(rows[:, :16].copy().tobytes()),
                                "input_bytes": int(rows[:, :16].size)}
    results["scope"] = {"dataset_id": 160, "rows": 220, "writers": 11, "all_evaluation": True,
                        "orientation_certified": False, "primary_alignment_arm": None,
                        "candidate_or_orientation_selection": False, "fitting_performed": False,
                        "public_external_fixed_candidate_transfer": True}
    save("sample_identity.json", identities)
    with (HERE / "outputs.npz").open("xb") as stream:
        np.savez_compressed(stream, **arrays)
    save("results.json", results)
    files = {name: HERE / name for name in ("PLAN.md", "LOCK.json", "run.py", "preprocess.py", "fixed_helpers.py",
             "PREPROCESS_IDENTITY.json", "access_started.json", "acquisition.json", "sample_identity.json", "outputs.npz", "results.json", "uji.zip")}
    files.update({"source/" + relative: SOURCE / relative for relative, _ in FIXED.values()})
    files["source/pen_scalar.so"] = SOURCE / "pen_scalar.so"
    manifest = {"files": {name: {"sha256": sha(path.read_bytes()), "bytes": path.stat().st_size} for name, path in files.items()},
                "runtime": {"python": sys.version, "numpy": np.__version__, "platform": platform.platform()},
                "cost": {"process_cpu_seconds": time.process_time() - START_CPU,
                         "child_cpu_seconds": resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime + resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
                         "wall_seconds": time.perf_counter() - START_WALL,
                         "scope": "imports, bounded download, parsing, eight forwards, metrics and result writes; excludes interpreter startup, final manifest write and research"}}
    save("MANIFEST.json", manifest)
    print(json.dumps({"completed": True, "results_sha256": sha((HERE / "results.json").read_bytes()), "cost": manifest["cost"]}))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        save("FAILED.json", {"type": type(error).__name__, "error": str(error),
                             "process_cpu_seconds": time.process_time() - START_CPU,
                             "wall_seconds": time.perf_counter() - START_WALL,
                             "model_scores_reported": False})
        raise
