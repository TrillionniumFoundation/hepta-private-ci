"""Independent synthetic input-isolation qualification; never fetch MNIST."""

import gzip
import hashlib
import inspect
import json
from pathlib import Path
import platform
import struct
import tempfile
import time
from unittest import mock
import zipfile

import numpy as np

import prepare_inputs as prep
import training_inputs as ti


def require_error(function, *args, **kwargs):
    try:
        function(*args, **kwargs)
    except (ValueError, FileNotFoundError, TypeError, OSError):
        return
    raise AssertionError("Expected a fail-closed rejection")


def scalar_area(image):
    """Integer half-pixel areas: each output has49 quarter-pixel area units."""
    out = np.zeros(64, dtype="<f4")
    for i in range(8):
        for j in range(8):
            numerator = 0
            for y in range(28):
                wy = max(0, min(7 * (i + 1), 2 * (y + 1)) - max(7 * i, 2 * y))
                for x in range(28):
                    wx = max(0, min(7 * (j + 1), 2 * (x + 1)) - max(7 * j, 2 * x))
                    numerator += int(image[y, x]) * wy * wx
            out[8 * i + j] = numerator / (49 * 255)
    return out


def brute_quarantine(raw, clean, slices, observed_clean):
    """Pairwise byte comparison, no production digest table or decision calls."""
    retained, prior_rows, removed = {}, [], []
    for role in ("sealed", "development", "fit"):
        retained[role] = []
        for row in range(*slices[role]):
            old = any(np.array_equal(clean[row], a) for a in observed_clean)
            duplicate = any((raw[row].shape == raw[k].shape and np.array_equal(raw[row], raw[k]))
                            or np.array_equal(clean[row], clean[k]) for k in prior_rows)
            if (role == "sealed" and old) or duplicate:
                removed.append((role, row))
            else:
                retained[role].append(row)
                prior_rows.append(row)
    return retained, sorted(removed)


def main():
    started = time.monotonic()
    checks = []
    rng = np.random.Generator(np.random.PCG64(2026122719))
    images = rng.integers(0, 256, size=(12, 28, 28), dtype=np.uint8)
    images[0] = 0
    images[1] = 255
    actual = prep.area_average_28_to_8(images)
    exact = np.stack([scalar_area(image) for image in images])
    assert np.array_equal(actual, exact)
    large = np.tile(images, (90, 1, 1))
    assert np.array_equal(prep.area_average_28_to_8(large), np.tile(exact, (90, 1)))
    checks.append({"name": "integer_area_reference_and1000_row_chunk_boundary", "passed": True,
                   "scalar_reference_images": len(images), "maximum_float32_difference": 0})

    raw = struct.pack(">IIII", 2051, 12, 28, 28) + images.tobytes()
    blob = gzip.compress(raw, mtime=0)
    contract = {"magic": 2051, "shape": [12, 28, 28],
                "maximum_compressed_bytes": 20000, "md5": hashlib.md5(blob).hexdigest()}
    parsed, ident = prep.parse_idx(blob, contract)
    assert np.array_equal(parsed, images)
    for bad in ({**contract, "magic": 2049}, {**contract, "shape": [11, 28, 28]},
                {**contract, "maximum_compressed_bytes": 1}, {**contract, "md5": "0" * 32},
                {**contract, "sha256": "0" * 64}):
        require_error(prep.parse_idx, blob, bad)
    oversized = gzip.compress(raw + b"x", mtime=0)
    require_error(prep.parse_idx, oversized, {**contract, "md5": hashlib.md5(oversized).hexdigest()})
    checks.append({"name": "idx_exact_eof_shape_bounds_and_source_identity", "passed": True,
                   "invalid_cases": 6, "fixture_only_identity": ident})

    raw = rng.integers(0, 256, size=(100, 28, 28), dtype=np.uint8)
    clean = prep.area_average_28_to_8(raw)
    for dst, src in ((0, 91), (1, 80), (81, 92), (3, 2)):
        raw[dst], clean[dst] = raw[src].copy(), clean[src].copy()
    clean[5] = clean[4].copy()  # Distinct raw pixels with equal canonical pixels.
    observed_clean = [clean[90].copy(), clean[6].copy()]
    prior = {"raw": {}, "canonical": {ti.array_identity(c): {"source": "synthetic_history", "id": i}
                                             for i, c in enumerate(observed_clean)}}
    slices = {"fit": [0, 80], "development": [80, 90], "sealed": [90, 100]}
    order = np.arange(100, dtype="<i4")
    kept, report = prep.deduplicate(raw, clean, order, slices, prior)
    expected, removed = brute_quarantine(raw, clean, slices, observed_clean)
    assert {k: v.tolist() for k, v in kept.items()} == expected
    assert sorted((r["role"], r["id"]) for r in report["quarantine"]) == removed
    assert report["passed_retention"] and report["counts"]["sealed"]["retained"] == 9
    assert report["counts"]["development"]["retained"] == 9
    assert report["counts"]["fit"]["retained_previously_observed"] == 1
    assert "label" not in str(inspect.signature(prep.deduplicate))
    failed_prior = {"raw": {}, "canonical": {**prior["canonical"],
        ti.array_identity(clean[99]): {"source": "synthetic_history", "id": 99}}}
    failed_kept, failed = prep.deduplicate(raw, clean, order, slices, failed_prior)
    assert not failed["passed_retention"] and len(failed_kept["sealed"]) == 8
    assert all(int(row) in order[slice(*slices[role])] for role in kept for row in kept[role])
    require_error(prep.deduplicate, raw, clean, order[::-1].copy(), {**slices, "fit": [-80, 80]}, prior)
    checks.append({"name": "independent_pairwise_quarantine_priority_no_refill_and90pct_stop",
                   "passed": True, "counts": report["counts"], "quarantined": len(removed),
                   "labels_used": False})

    pool = np.arange(1078, dtype="<i8")
    indices = ti.epoch_order(pool, 0, source="old")
    assert len(indices) == 50000
    for a in range(0, 50000 - len(pool) + 1, len(pool)):
        assert np.array_equal(np.sort(indices[a:a + len(pool)]), np.arange(len(pool)))
    full = np.arange(50000, dtype="<i8")
    new_order = ti.epoch_order(full, 3, source="new")
    assert np.array_equal(np.sort(new_order), full)
    assert np.array_equal(new_order, ti.epoch_order(full, 3, source="new"))
    assert not np.array_equal(new_order, ti.epoch_order(full, 4, source="new"))
    clean = rng.random((257, 64), dtype=np.float32)
    whole = ti.corrupt(clean, epoch=2, visit_start=176)
    parts = [ti.corrupt(clean[a:b], epoch=2, visit_start=176 + a)
             for a, b in ((0, 37), (37, 165), (165, 257))]
    assert all(np.array_equal(whole[k], np.concatenate([p[k] for p in parts])) for k in (0, 1))
    fixed = ti.fixed_corruption(clean, np.arange(257, dtype="<i8"), role="development")
    reverse = ti.fixed_corruption(clean[::-1], np.arange(256, -1, -1, dtype="<i8"), role="development")
    assert all(np.array_equal(fixed[k], reverse[k][::-1]) for k in (0, 1))
    assert not np.array_equal(fixed[0], ti.fixed_corruption(clean, np.arange(257, dtype="<i8"), role="sealed")[0])
    for call in (lambda: ti.corrupt(clean, epoch=True, visit_start=0),
                 lambda: ti.corrupt(clean.astype(np.float64), epoch=0, visit_start=0),
                 lambda: ti.corrupt(clean, epoch=0, visit_start=49999),
                 lambda: ti.epoch_order(np.array([1, 1], dtype="<i8"), 0, source="new")):
        require_error(call)
    checks.append({"name": "paired_order_cycle_balance_and_batch_resume_invariant_corruption",
                   "passed": True, "old_visits": len(indices),
                   "new_order_identity": ti.array_identity(new_order),
                   "fixture_x_identity": ti.array_identity(whole[0]),
                   "fixture_sigma_identity": ti.array_identity(whole[1])})

    with tempfile.TemporaryDirectory(prefix="ndu_capability_schema_") as td:
        folder = Path(td) / "training"
        folder.mkdir()
        datasets = {}
        for role, n, first_id in (("old_fit", 1078, 0), ("new_fit", 45000, 0),
                                  ("development", 4500, 45000)):
            target = rng.random((n, 64), dtype=np.float32)
            data = {"id": np.arange(first_id, first_id + n, dtype="<i8"),
                    "target": target, "label": rng.integers(0, 10, size=n, dtype="<i8")}
            if role == "development":
                data["x"], data["noise_sigma"] = ti.fixed_corruption(target, data["id"], role=role)
            ti.validate_dataset(data, role)
            datasets[role + ".npz"] = prep.write_npz(folder / (role + ".npz"), data)
        prep.write_json(folder / "TRAINING_IDENTITY.json", {
            "schema": "hepta.ndu.capability-training-inputs.v1",
            "roles": ["old_fit", "new_fit", "development"],
            "contains_sealed_or_source_data": False, "files": datasets})
        pin = ti.sha256(folder / "TRAINING_IDENTITY.json")
        loaded = [len(ti.load_training(folder, r, expected_manifest_sha256=pin)["id"])
                  for r in ("old_fit", "new_fit", "development")]
        assert loaded == [1078, 45000, 4500]
        require_error(ti.load_training, folder, "sealed", expected_manifest_sha256=pin)
        require_error(ti.load_training, folder, "../sealed", expected_manifest_sha256=pin)
        require_error(ti.load_training, folder, "new_fit", expected_manifest_sha256="0" * 64)
        extra = folder / "sealed_targets.npz"
        extra.write_bytes(b"not allowed")
        require_error(ti.load_training, folder, "new_fit", expected_manifest_sha256=pin)
        extra.unlink()
        package = Path(td) / "TRAINING_INPUTS.zip"
        package_record = prep.package(folder, package)
        with zipfile.ZipFile(package) as archive:
            assert set(archive.namelist()) == set(datasets) | {"TRAINING_IDENTITY.json"}
            assert archive.testzip() is None
        with (folder / "new_fit.npz").open("ab") as handle:
            handle.write(b"tampered")
        require_error(ti.load_training, folder, "new_fit", expected_manifest_sha256=pin)
        checks.append({"name": "complete_training_schema_and_sealed_exclusion_package",
                       "passed": True, "synthetic_role_counts": loaded,
                       "package_identity": package_record,
                       "all_training_inputs_synthetic": True})
        closed = Path(td) / "closed.json"
        prep.write_json(closed, {"status": "closed"})
        with mock.patch.object(prep.urllib.request, "urlopen", side_effect=AssertionError("No network allowed")) as network:
            require_error(prep.prepare, Path(td) / "old", Path(td) / "not_created", closed, ti.sha256(closed))
            assert not network.called and not (Path(td) / "not_created").exists()
        checks.append({"name": "closed_gate_prevents_download_and_output_creation", "passed": True})

    old_root = Path(__file__).resolve().parents[1] / "restored"
    pins = json.loads((prep.HERE / "REFERENCE_PINS.json").read_text())
    _, old_records = prep.load_old_references(old_root, pins)
    assert sum(r["rows"] for r in old_records.values()) == 5620
    checks.append({"name": "actual_old5620_raw_clean_identity_and_three_F32_checkpoints",
                   "passed": True, "old_records": old_records,
                   "old_evaluation_label_arrays_read": False,
                   "new_mnist_train_images_or_labels_read": False})
    result = {"schema": "hepta.ndu.capability-input-qualification.v1", "passed": True,
              "checks": checks, "new_mnist_data_downloaded": False,
              "sealed_holdout_used": False, "any_model_training_or_evaluation": False,
              "source_sha256": {n: ti.sha256(prep.HERE / n) for n in
                  ("prepare_inputs.py", "training_inputs.py", "qualify_inputs.py", "PROTOCOL.json", "REFERENCE_PINS.json")},
              "wall_seconds": time.monotonic() - started,
              "environment": {"python": platform.python_version(), "numpy": np.__version__},
              "limits": ["No production ingest executed; real publisher bytes will be checked after source publication.",
                         "Exact duplicate exclusion does not establish writer independence."]}
    path = prep.HERE / "INPUT_QUALIFICATION.json"
    prep.write_json(path, result)
    print(json.dumps({"passed": True, "checks": len(checks), "file": str(path),
                      "sha256": ti.sha256(path), "new_data_read": False}))


if __name__ == "__main__":
    main()
