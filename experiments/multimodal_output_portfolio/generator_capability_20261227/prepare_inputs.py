"""Curate the published MNIST-training split without exposing sealed data to fit.

Production entry requires a byte-pinned publication gate before any new image
or label download. Deduplication accepts pixels/IDs only, and runs before the
new label archive is parsed. Training workers receive TRAINING_INPUTS.zip only.
"""

import argparse
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import re
import struct
import time
import traceback
import urllib.request
import zipfile

import numpy as np

from training_inputs import (array_identity, fixed_corruption, sha256,
                             validate_dataset)


HERE = Path(__file__).resolve().parent
ROLES = ("sealed", "development", "fit")


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def file_identity(path):
    path = Path(path)
    return {"bytes": path.stat().st_size, "sha256": sha256(path)}


def checked_file(path, contract):
    if file_identity(path) != {k: contract[k] for k in ("bytes", "sha256")}:
        raise ValueError("Pinned file identity mismatch: " + str(path))


def area_average_28_to_8(images):
    """The same fixed mapping used for the now-historical test10000 study."""
    images = np.asarray(images)
    if images.dtype != np.uint8 or images.ndim != 3 or images.shape[1:] != (28, 28):
        raise ValueError("Expected native uint8 MNIST images [N,28,28]")
    left = np.maximum(3.5 * np.arange(8)[:, None], np.arange(28)[None, :])
    right = np.minimum(3.5 * (np.arange(8)[:, None] + 1), np.arange(28)[None, :] + 1)
    matrix = np.maximum(0.0, right - left) / 3.5
    # Fixed chunks bound transient float64 source images; they do not choose rows.
    out = np.empty((len(images), 64), dtype="<f4")
    for start in range(0, len(images), 1000):
        resized = matrix @ (images[start:start + 1000].astype(np.float64) / 255.0) @ matrix.T
        out[start:start + 1000] = resized.astype("<f4").reshape(-1, 64)
    return out


def parse_idx(blob, contract):
    """Bounded gzip/IDX parser with exact shape, digest, header and EOF checks."""
    if len(blob) > contract["maximum_compressed_bytes"]:
        raise ValueError("Compressed source exceeds the declared byte bound")
    if hashlib.md5(blob).hexdigest() != contract["md5"]:
        raise ValueError("Published source MD5 mismatch")
    if "sha256" in contract and hashlib.sha256(blob).hexdigest() != contract["sha256"]:
        raise ValueError("Previously observed source SHA256 mismatch")
    shape = tuple(contract["shape"])
    header_bytes = 4 * (1 + len(shape))
    expected = header_bytes + math.prod(shape)
    with gzip.GzipFile(fileobj=io.BytesIO(blob)) as stream:
        raw = stream.read(expected + 1)
    if len(raw) != expected:
        raise ValueError("IDX decompressed byte length mismatch")
    header = struct.unpack(">" + "I" * (1 + len(shape)), raw[:header_bytes])
    if header != (contract["magic"], *shape):
        raise ValueError("IDX header mismatch")
    array = np.frombuffer(raw, dtype=np.uint8, offset=header_bytes).reshape(shape).copy()
    return array, {"compressed_bytes": len(blob),
                   "compressed_sha256": hashlib.sha256(blob).hexdigest(),
                   "decompressed_bytes": len(raw),
                   "decompressed_sha256": hashlib.sha256(raw).hexdigest(),
                   "published_md5_verified": True,
                   "array_identity": array_identity(array)}


def row_keys(raw, clean):
    raw, clean = np.asarray(raw), np.asarray(clean)
    if (raw.dtype != np.uint8 or raw.ndim not in (2, 3)
            or clean.dtype != np.dtype("<f4") or clean.shape != (len(raw), 64)
            or not np.isfinite(clean).all() or np.any(clean < 0) or np.any(clean > 1)):
        raise ValueError("Invalid native/canonical duplicate-check arrays")
    # Canonical hashes deliberately share a domain across both image sources.
    return ([array_identity(row) for row in raw],
            [array_identity(row) for row in clean])


def deduplicate(raw, clean, order, role_slices, prior):
    """Label-blind quarantine; labels are absent from this function signature.

    `prior` maps raw/canonical hashes to an observed source/row descriptor.
    Retained row order is always a subsequence of the data-independent split.
    """
    order = np.asarray(order)
    if (order.dtype != np.dtype("<i4") or order.shape != (len(raw),)
            or not np.array_equal(np.sort(order), np.arange(len(raw)))):
        raise ValueError("Split is not the complete fixed row-ID permutation")
    if set(role_slices) != set(ROLES):
        raise ValueError("Exactly three split roles are required")
    for bounds in role_slices.values():
        if (not isinstance(bounds, (list, tuple)) or len(bounds) != 2
                or any(type(v) is not int for v in bounds)
                or not 0 <= bounds[0] < bounds[1] <= len(order)):
            raise ValueError("Role bounds must be explicit valid integer intervals")
    covered = np.concatenate([order[slice(*role_slices[role])] for role in ROLES])
    if len(covered) != len(order) or len(np.unique(covered)) != len(order):
        raise ValueError("Split role slices overlap or omit rows")
    keys = dict(zip(("raw", "canonical"), row_keys(raw, clean)))
    occupied = {"raw": {}, "canonical": {}}
    kept, quarantine, historical_retained = {}, [], {}
    for role in ROLES:
        keep, historical = [], 0
        start, stop = role_slices[role]
        for original_id in order[start:stop]:
            row_id = int(original_id)
            historical_matches = [
                {"key": kind, "reference": prior[kind][keys[kind][row_id]]}
                for kind in keys if keys[kind][row_id] in prior[kind]]
            duplicate_matches = [
                {"key": kind, "retained": occupied[kind][keys[kind][row_id]]}
                for kind in keys if keys[kind][row_id] in occupied[kind]]
            reason = None
            if role == "sealed" and historical_matches:
                reason, matches = "sealed_matches_previously_observed_pixels", historical_matches
            elif duplicate_matches:
                reason, matches = "matches_retained_equal_or_higher_priority_row", duplicate_matches
            if reason is not None:
                quarantine.append({"role": role, "id": row_id, "reason": reason,
                                   "matches": matches})
                continue
            keep.append(row_id)
            historical += bool(historical_matches)
            for kind in keys:
                occupied[kind][keys[kind][row_id]] = {"role": role, "id": row_id}
        kept[role] = np.asarray(keep, dtype="<i8")
        historical_retained[role] = historical
    counts = {role: {"nominal": role_slices[role][1] - role_slices[role][0],
                     "retained": len(kept[role]),
                     "quarantined": role_slices[role][1] - role_slices[role][0] - len(kept[role]),
                     "retained_previously_observed": historical_retained[role],
                     "id_identity": array_identity(kept[role])} for role in ROLES}
    # Verify the actual retained keys, not just the branch decisions above.
    for kind in keys:
        sets = {role: {keys[kind][int(i)] for i in kept[role]} for role in ROLES}
        if any(len(sets[role]) != len(kept[role]) for role in ROLES):
            raise AssertionError("A duplicate survived within a retained role")
        if any(sets[a] & sets[b] for a, b in
               (("sealed", "development"), ("sealed", "fit"), ("development", "fit"))):
            raise AssertionError("A duplicate survived across retained roles")
        if sets["sealed"] & set(prior[kind]):
            raise AssertionError("An observed duplicate survived in sealed data")
    passed = all(10 * counts[r]["retained"] >= 9 * counts[r]["nominal"] for r in ROLES)
    return kept, {"schema": "hepta.ndu.label-blind-quarantine.v1", "passed_retention": passed,
                  "labels_supplied_to_deduplication": False, "no_refill": True,
                  "counts": counts, "quarantine": quarantine,
                  "writer_independence_established": False}


def load_old_references(old_root, pins):
    """Read clean pixels/IDs only; do not access old evaluation label arrays."""
    old_root = Path(old_root)
    prior, records = {"raw": {}, "canonical": {}}, {}
    for role, pin in pins["old_references"].items():
        path = old_root / pin["path"]
        checked_file(path, pin)
        with np.load(path, allow_pickle=False) as archive:
            clean = archive[pin["clean_key"]].copy()
            ids = archive[pin["id_key"]].copy()
            raw = (archive[pin["raw_key"]].copy() if pin["raw_key"] is not None
                   else np.rint(clean * 16.0).astype(np.uint8))
        if (len(clean) != pin["rows"] or ids.dtype != np.dtype("<i8")
                or len(np.unique(ids)) != len(ids)
                or not np.array_equal(clean, (raw.astype(np.float64) / 16.0).astype("<f4"))
                or array_identity(raw) != pin["raw_pixels_identity"]
                or array_identity(clean) != pin["clean_identity"]
                or array_identity(ids) != pin["id_identity"]):
            raise ValueError("Original raw/clean/ID reference identity mismatch")
        for kind, hashes in zip(("raw", "canonical"), row_keys(raw, clean)):
            for row_id, digest in zip(ids, hashes):
                prior[kind].setdefault(digest, {"source": role, "id": int(row_id)})
        records[role] = {"file": file_identity(path), "rows": len(clean),
                         "raw_identity": array_identity(raw),
                         "clean_identity": array_identity(clean),
                         "evaluation_labels_accessed": False}
    if sum(v["rows"] for v in records.values()) != 5620:
        raise ValueError("Original historical reference must contain 5620 rows")
    for pin in pins["checkpoints"].values():
        checked_file(old_root / pin["path"], pin)
    return prior, records


def fetch_source(directory, name, urls, contract):
    directory = Path(directory)
    path = directory / name
    if path.exists():
        raise FileExistsError("Source preparation never overwrites " + str(path))
    failures = []
    for url in urls:
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                blob = response.read(contract["maximum_compressed_bytes"] + 1)
            if (len(blob) > contract["maximum_compressed_bytes"]
                    or hashlib.md5(blob).hexdigest() != contract["md5"]
                    or ("sha256" in contract and hashlib.sha256(blob).hexdigest() != contract["sha256"])):
                raise ValueError("Source length or pinned digest mismatch")
            with path.open("xb") as handle:
                handle.write(blob)
            return {"url": url, **file_identity(path), "prior_failures": failures}
        except (OSError, ValueError) as error:
            failures.append({"url": url, "type": type(error).__name__, "message": str(error)})
    raise RuntimeError("All registered source mirrors failed: " + json.dumps(failures))


def verify_ingest_gate(gate_path, expected_sha256):
    """Verify the published source bindings before data download or parsing."""
    if sha256(gate_path) != expected_sha256:
        raise ValueError("Ingest publication-gate bytes differ from the released identity")
    gate = json.loads(Path(gate_path).read_text())
    required = {"PROTOCOL.json", "REFERENCE_PINS.json", "prepare_inputs.py",
                "training_inputs.py", "split_draft/mnist_train_row_order.npy"}
    if (gate.get("schema") != "hepta.ndu.capability-ingest-publication-gate.v1"
            or gate.get("status") != "source_protocol_published"
            or gate.get("repository") != "TrillionniumFoundation/hepta-private-ci"
            or gate.get("study_id") != "generator_capability_20261227"
            or gate.get("allow_ingest") is not True
            or gate.get("allows_sealed_evaluation") is not False
            or not re.fullmatch("[0-9a-f]{40}", gate.get("source_commit", ""))
            or set(gate.get("source_sha256", {})) != required):
        raise ValueError("Source/protocol publication gate is incomplete or closed")
    for name, digest in gate["source_sha256"].items():
        if sha256(HERE / name) != digest:
            raise ValueError("Published preparation source mismatch: " + name)
    return gate


def write_npz(path, arrays):
    with Path(path).open("xb") as handle:
        np.savez_compressed(handle, **arrays)
    return {**file_identity(path), "arrays": {
        name: {"dtype": a.dtype.str, "shape": list(a.shape), "sha256": array_identity(a)}
        for name, a in arrays.items()}}


def package(directory, destination):
    """Preserve each complete archive and its manifest with fixed outer headers."""
    with zipfile.ZipFile(destination, "x", compression=zipfile.ZIP_STORED) as archive:
        for path in sorted(Path(directory).iterdir()):
            if not path.is_file():
                raise ValueError("Package must contain regular files only")
            info = zipfile.ZipInfo(path.name, date_time=(1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o600 << 16
            archive.writestr(info, path.read_bytes())
    return file_identity(destination)


def prepare(old_root, output, gate_path, expected_gate_sha256):
    started, cpu_started = time.monotonic(), time.process_time()
    gate = verify_ingest_gate(gate_path, expected_gate_sha256)
    protocol = json.loads((HERE / "PROTOCOL.json").read_text())
    pins = json.loads((HERE / "REFERENCE_PINS.json").read_text())
    if sha256(HERE / "REFERENCE_PINS.json") != protocol["historical_reference"]["pins_sha256"]:
        raise ValueError("Reference pins are not bound by the preparation protocol")
    split_path = HERE / protocol["split"]["permutation_file"]
    if sha256(split_path) != protocol["split"]["permutation_sha256"]:
        raise ValueError("Fixed row permutation identity mismatch")
    order = np.load(split_path, allow_pickle=False)
    if order.dtype != np.dtype("<i4") or order.shape != (60000,):
        raise ValueError("Published row permutation has the wrong schema")
    # Validate all old references before initiating a new-data download.
    prior, old_records = load_old_references(old_root, pins)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    source_dir, artifacts = output / "curator_source", output / "artifacts"
    source_dir.mkdir()
    artifacts.mkdir()
    stage = "gate_verified_before_download"
    write_json(output / "PRE_DATA_GATE.json", {"gate_sha256": expected_gate_sha256,
               "source_commit": gate["source_commit"], "new_data_download_attempted": False,
               "sealed_evaluation_allowed": False})
    try:
        downloads = {}
        stage = "download_sources"
        for name, contract in protocol["new_source"]["files"].items():
            downloads[name] = fetch_source(source_dir, name,
                [base + name for base in protocol["new_source"]["download_bases"]], contract)
        hist = protocol["historical_reference"]["historical_image_file"]
        downloads[hist["name"]] = fetch_source(source_dir, hist["name"], [hist["url"]], hist)
        stage = "label_blind_images_and_deduplication"
        images, image_identity = parse_idx((source_dir / "train-images-idx3-ubyte.gz").read_bytes(),
                             protocol["new_source"]["files"]["train-images-idx3-ubyte.gz"])
        old_images, hist_identity = parse_idx((source_dir / hist["name"]).read_bytes(), hist)
        hist_clean = area_average_28_to_8(old_images)
        hp = pins["historical_mnist"]
        if (array_identity(old_images) != hp["raw_image_identity"]
                or array_identity(hist_clean) != hp["clean_identity"]
                or any(hist_identity[k] != hp["images"][k] for k in
                       ("compressed_bytes", "compressed_sha256", "decompressed_bytes", "decompressed_sha256"))):
            raise ValueError("Historical MNIST raw/canonical identity changed")
        for kind, hashes in zip(("raw", "canonical"), row_keys(old_images, hist_clean)):
            for row_id, digest in enumerate(hashes):
                prior[kind].setdefault(digest, {"source": "historical_mnist_test", "id": row_id})
        clean = area_average_28_to_8(images)
        kept, quarantine = deduplicate(images, clean, order, protocol["split"]["roles"], prior)
        write_json(artifacts / "QUARANTINE.json", quarantine)
        if not quarantine["passed_retention"]:
            raise ValueError("At least one label-blind retained pool fell below90%; no refill permitted")
        stage = "parse_labels_after_deduplication"
        labels8, label_identity = parse_idx((source_dir / "train-labels-idx1-ubyte.gz").read_bytes(),
                             protocol["new_source"]["files"]["train-labels-idx1-ubyte.gz"])
        labels = labels8.astype("<i8")
        if np.any(labels > 9):
            raise ValueError("MNIST labels outside registered digit classes")
        training, sealed = output / "training", output / "sealed"
        training.mkdir()
        sealed.mkdir()
        old_pin = pins["old_references"]["old_fit"]
        with np.load(Path(old_root) / old_pin["path"], allow_pickle=False) as old_archive:
            old_fit = {k: old_archive[k].copy() for k in ("id", "target", "label")}
        fit_ids, dev_ids, sealed_ids = kept["fit"], kept["development"], kept["sealed"]
        new_fit = {"id": fit_ids, "target": clean[fit_ids], "label": labels[fit_ids]}
        development = {"id": dev_ids, "target": clean[dev_ids], "label": labels[dev_ids]}
        development["x"], development["noise_sigma"] = fixed_corruption(
            development["target"], dev_ids, role="development")
        tfiles = {}
        for role, arrays in (("old_fit", old_fit), ("new_fit", new_fit), ("development", development)):
            validate_dataset(arrays, role)
            tfiles[role + ".npz"] = write_npz(training / (role + ".npz"), arrays)
        dataset = {"schema": "hepta.ndu.capability-training-inputs.v1",
                   "roles": ["old_fit", "new_fit", "development"],
                   "contains_sealed_or_source_data": False,
                   "files": tfiles, "protocol_sha256": sha256(HERE / "PROTOCOL.json"),
                   "preparation_gate_sha256": expected_gate_sha256,
                   "new_data_license": {k: protocol["new_source"][k] for k in
                       ("attribution", "license_reported_by_official_keras_docs", "license_url")},
                   "row_allocation": quarantine["counts"],
                   "checkpoints": pins["checkpoints"]}
        write_json(training / "TRAINING_IDENTITY.json", dataset)
        sx, ss = fixed_corruption(clean[sealed_ids], sealed_ids, role="sealed")
        sfiles = {"sealed_inputs.npz": write_npz(sealed / "sealed_inputs.npz",
                    {"id": sealed_ids, "x": sx, "noise_sigma": ss}),
                  "sealed_targets.npz": write_npz(sealed / "sealed_targets.npz",
                    {"id": sealed_ids, "target": clean[sealed_ids], "label": labels[sealed_ids]})}
        sealed_identity = {"schema": "hepta.ndu.capability-sealed-inputs.v1", "files": sfiles,
                           "rows": len(sealed_ids), "role": "sealed_until_all12_candidates_published",
                           "evaluation_authorized": False,
                           "protocol_sha256": sha256(HERE / "PROTOCOL.json"),
                           "preparation_gate_sha256": expected_gate_sha256,
                           "new_data_license": dataset["new_data_license"]}
        write_json(sealed / "SEALED_IDENTITY.json", sealed_identity)
        stage = "package_role_isolated_artifacts"
        packages = {"TRAINING_INPUTS.zip": package(training, artifacts / "TRAINING_INPUTS.zip"),
                    "SEALED_INPUTS.zip": package(sealed, artifacts / "SEALED_INPUTS.zip")}
        if sum(p.stat().st_size for p in artifacts.iterdir()) > 31 * 1024 * 1024:
            raise ValueError("Artifact payload exceeds31MiB reserved envelope; preserve originals as partial")
        receipt = {"schema": "hepta.ndu.capability-preparation.v1", "status": "complete",
                   "protocol_sha256": sha256(HERE / "PROTOCOL.json"),
                   "source_gate_sha256": expected_gate_sha256,
                   "reference_pins_sha256": sha256(HERE / "REFERENCE_PINS.json"),
                   "split_sha256": sha256(split_path), "downloads": downloads,
                   "old_reference_identities": old_records,
                   "historical_mnist_identity": hist_identity,
                   "new_source_image_identity": image_identity, "new_source_label_identity": label_identity,
                   "all_new_clean_identity": array_identity(clean),
                   "training_manifest": file_identity(training / "TRAINING_IDENTITY.json"),
                   "sealed_manifest": file_identity(sealed / "SEALED_IDENTITY.json"),
                   "packages": packages, "quarantine": file_identity(artifacts / "QUARANTINE.json"),
                   "retained_counts": quarantine["counts"],
                   "new_labels_parsed_after_deduplication": True,
                   "sealed_evaluation_executed": False, "training_executed": False,
                   "writer_independence_established": False,
                   "time": {"wall_seconds": time.monotonic() - started,
                            "process_cpu_seconds": time.process_time() - cpu_started},
                   "environment": {"python": platform.python_version(), "numpy": np.__version__,
                                   "platform": platform.platform()},
                   "source_sha256": gate["source_sha256"]}
        write_json(artifacts / "PREPARATION_RECEIPT.json", receipt)
        return receipt
    except BaseException as error:
        write_json(artifacts / "FAILED_PREPARATION.json", {
            "schema": "hepta.ndu.capability-preparation-failure.v1", "status": "failed",
            "stage": stage, "exception": type(error).__name__, "message": str(error),
            "traceback": traceback.format_exc(), "source_gate_sha256": expected_gate_sha256,
            "partial_originals_preserved": True, "never_treat_partial_packages_as_success": True,
            "wall_seconds": time.monotonic() - started,
            "process_cpu_seconds": time.process_time() - cpu_started})
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--publication-gate", type=Path, required=True)
    parser.add_argument("--expected-gate-sha256", required=True)
    args = parser.parse_args()
    result = prepare(args.old_root, args.output, args.publication_gate, args.expected_gate_sha256)
    print(json.dumps({"status": result["status"], "retained_counts": result["retained_counts"],
                      "training_manifest": result["training_manifest"],
                      "sealed_evaluation_executed": False}, sort_keys=True))


if __name__ == "__main__":
    main()
