"""Prepare a local official ZIP after source freeze; no model evaluation."""
import argparse
import csv
import hashlib
import io
from pathlib import Path
import platform
import zipfile
from urllib.parse import urlsplit, unquote

import numpy as np

from contract import (HERE, PAGE, ID_BASE, RAW_ROWS, frozen, verify_group, read_json,
                      require, sha, write_npz, write_json, finish)


def parse_member(raw, count):
    rows = list(csv.reader(io.StringIO(raw.decode("ascii"))))
    require(len(rows) == count and all(len(row) == 65 for row in rows), "UCI row/column mismatch")
    require(all(value.strip().isdigit() for row in rows for value in row), "Noninteger UCI field")
    array = np.asarray([[int(value) for value in row] for row in rows], dtype=np.int64)
    require(np.all((array[:, :64] >= 0) & (array[:, :64] <= 16))
            and np.isin(array[:, 64], np.arange(10)).all(), "UCI pixel/label range")
    return array


def original_rows(bundle, fixed):
    verify_group(bundle, fixed["reference_bundle_sha256"])
    pixels, labels, indices = np.empty((1797, 64)), np.empty(1797, dtype=np.int64), []
    for name in ("train.npz", "validation_targets.npz", "test_targets.npz"):
        with np.load(Path(bundle) / "data" / name, allow_pickle=False) as data:
            ids, clean, label = data["id"], data["target"], data["label"]
            require(ids.dtype == np.int64 and np.all((ids >= 0) & (ids < 1797))
                    and clean.shape == (len(ids), 64) and label.shape == ids.shape,
                    "Original bundle row identity")
            pixels[ids], labels[ids] = clean, label
            indices.extend(ids.tolist())
    require(sorted(indices) == list(range(1797)), "Original ids are not a complete partition")
    integers = np.rint(pixels * 16).astype(np.int64)
    require(np.array_equal(integers / 16, pixels) and np.all((integers >= 0) & (integers <= 16)),
            "Original pixels are not exact 4-bit counts")
    return np.column_stack((integers, labels))


def prepare(args):
    fixed = frozen()
    archive, out = Path(args.archive), Path(args.output)
    receipt = read_json(args.acquisition_receipt)
    archive_sha = sha(archive)
    url = urlsplit(receipt["resolved_download_url"])
    path = unquote(url.path)
    require(url.scheme == "https" and url.hostname in {"archive.ics.uci.edu", "www.archive.ics.uci.edu"}
            and url.port in (None, 443) and not url.username and not url.password
            and path.startswith("/static/public/80/") and path.endswith(".zip")
            and ".." not in Path(path).parts, "Unapproved acquisition URL")
    require(receipt["schema"] == "hepta.ndu.external-writers.acquisition.v1"
            and receipt["completed"] is True and receipt["dataset_page"] == PAGE
            and receipt["source_sha256"] == fixed["source_sha256"]["acquire_source.py"]
            and receipt["source_freeze_sha256"] == sha(HERE / "SOURCE_FREEZE.json")
            and receipt["archive_sha256"] == archive_sha
            and receipt["download"]["sha256"] == archive_sha
            and receipt["download"]["final_url"] == receipt["resolved_download_url"]
            and receipt["download"]["bytes"] == archive.stat().st_size
            and receipt["download"]["status"] == 200, "Acquisition identity mismatch")
    with zipfile.ZipFile(archive) as zipped:
        names = zipped.namelist()
        members = {}
        for name in ("optdigits.tra", "optdigits.tes"):
            require(names.count(name) == 1 and zipped.getinfo(name).file_size <= 2000000,
                    "Missing, duplicate or oversized required member")
            members[name] = zipped.read(name)
    original = original_rows(args.bundle, fixed)
    observed_test = parse_member(members["optdigits.tes"], 1797)
    require(np.array_equal(original, observed_test), "Official .tes differs from original frozen bundle")
    external = parse_member(members["optdigits.tra"], RAW_ROWS)
    old_groups = {}
    for old_id, row in enumerate(original[:, :64]):
        old_groups.setdefault(row.astype(np.uint8).tobytes(), []).append(old_id)
    seen, retained, mapping = {}, [], []
    for row_index, row in enumerate(external[:, :64]):
        key = row.astype(np.uint8).tobytes()
        overlap, prior = old_groups.get(key, []), seen.get(key)
        reasons = (["matches_original_clean_pixels"] if overlap else [])
        if prior is not None:
            reasons.append("repeats_earlier_external_clean_pixels")
        if not reasons:
            retained.append(row_index)
        mapping.append(dict(raw_row=row_index, id=ID_BASE + row_index, retained=not reasons,
                            reasons=reasons, original_ids=overlap, first_external_row=prior,
                            pixel_sha256=hashlib.sha256(key).hexdigest()))
        seen.setdefault(key, row_index)
    require(len(retained) > 0, "Empty retained cohort")
    rows = np.asarray(retained, dtype=np.int64)
    ids = rows + ID_BASE
    clean = (external[rows, :64] / 16.0).astype(np.float32)
    inputs, sigmas = np.empty((len(rows), 128), dtype=np.float32), np.empty(len(rows), dtype=np.float32)
    for index, sample_id in enumerate(ids):
        rng = np.random.default_rng(np.random.SeedSequence([20261220, int(sample_id)]))
        sigma = (0.05, 0.2, 0.4)[int(rng.integers(3))]
        noisy = np.clip(clean[index] + rng.normal(0.0, sigma, 64), 0.0, 1.0)
        visible = rng.random(64) >= 0.3
        inputs[index, :64], inputs[index, 64:] = noisy * visible, visible
        sigmas[index] = sigma
    out.mkdir(parents=True, exist_ok=False)
    write_npz(out / "inputs.npz", x=inputs, id=ids)
    write_npz(out / "targets.npz", target=clean, label=external[rows, 64], id=ids)
    write_npz(out / "corruption.npz", id=ids, raw_row=rows, sigma=sigmas)
    write_json(out / "row_mapping.json", mapping)
    write_json(out / "acquisition_receipt.json", receipt)
    require(sha(archive) == archive_sha, "Archive changed during preparation")
    verify_group(args.bundle, fixed["reference_bundle_sha256"])
    finish(out, dict(schema="hepta.external-writers.cohort.v1", dataset_page=PAGE,
        archive_sha256=archive_sha, acquisition_receipt_sha256=sha(args.acquisition_receipt),
        member_sha256={name: hashlib.sha256(raw).hexdigest() for name, raw in members.items()},
        original_1797_pixels_and_labels_exactly_verified=True, raw_rows=RAW_ROWS,
        retained_rows=len(rows), excluded_rows=RAW_ROWS - len(rows),
        original_overlap_rows=sum(bool(row["original_ids"]) for row in mapping),
        external_repeat_rows=sum(row["first_external_row"] is not None for row in mapping),
        exclusion_uses_labels=False, writer_ids_available=False,
        corruption_seed_sequence="[20261220,1000000+raw_row]", models_executed=False,
        numpy_version=np.__version__, python_version=platform.python_version()))
    print(f"Prepared {len(rows)} retained rows; excluded {RAW_ROWS - len(rows)}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "acquisition-receipt", "bundle", "output"):
        parser.add_argument("--" + name, required=True)
    prepare(parser.parse_args())
