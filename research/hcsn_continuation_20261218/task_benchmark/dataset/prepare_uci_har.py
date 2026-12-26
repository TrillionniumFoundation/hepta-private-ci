"""Prepare the official UCI HAR subject split without fitting any transform."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import sys
import time
import urllib.request
import zipfile
import zlib

import numpy as np


OFFICIAL_PAGE = (
    "https://archive.ics.uci.edu/dataset/240/"
    "human%2Bactivity%2Brecognition%2Busing%2Bsmartphones"
)
OFFICIAL_URL = (
    "https://archive.ics.uci.edu/static/public/240/"
    "human%2Bactivity%2Brecognition%2Busing%2Bsmartphones.zip"
)
CHANNELS = [
    "body_acc_x", "body_acc_y", "body_acc_z",
    "body_gyro_x", "body_gyro_y", "body_gyro_z",
    "total_acc_x", "total_acc_y", "total_acc_z",
]
PREFIX = "UCI HAR Dataset/"
MAX_ARCHIVE_BYTES = 128 * 1024 * 1024


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def file_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_json(path, value):
    temporary = path.with_name(path.name + ".partial")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    os.replace(temporary, path)


def download(cache, expected_hash):
    cache.mkdir(parents=True, exist_ok=True)
    archive = cache / "uci_har_official_outer.zip"
    transport = {"requested_url": OFFICIAL_URL, "cache_hit": archive.exists()}
    if not archive.exists():
        temporary = cache / (archive.name + ".partial")
        count = 0
        with urllib.request.urlopen(OFFICIAL_URL, timeout=60) as response:
            transport.update({
                "http_status": response.status,
                "final_url": response.url,
                "etag": response.headers.get("ETag"),
                "last_modified": response.headers.get("Last-Modified"),
            })
            with temporary.open("xb") as target:
                while chunk := response.read(1024 * 1024):
                    count += len(chunk)
                    if count > MAX_ARCHIVE_BYTES:
                        raise ValueError("Official archive exceeded the download bound")
                    target.write(chunk)
        os.replace(temporary, archive)
    digest = file_hash(archive)
    if expected_hash and digest != expected_hash:
        raise ValueError("Official outer archive does not match its frozen SHA256")
    return archive, transport, digest


def prepare(arguments):
    started = time.time()
    output = arguments.output_dir
    output.mkdir(parents=True, exist_ok=True)
    archive, transport, outer_hash = download(
        arguments.cache_dir, arguments.expected_outer_sha256
    )
    with zipfile.ZipFile(archive) as outer:
        inner_names = [name for name in outer.namelist() if name.endswith(".zip")]
        if inner_names != ["UCI HAR Dataset.zip"]:
            raise ValueError(f"Unexpected nested archive names: {inner_names}")
        outer_inventory = [
            {"path": item.filename, "bytes": item.file_size,
             "compressed_bytes": item.compress_size, "crc32": f"{item.CRC:08x}"}
            for item in outer.infolist()
        ]
        if outer.getinfo(inner_names[0]).file_size > MAX_ARCHIVE_BYTES:
            raise ValueError("Inner archive exceeded the size bound")
        inner_bytes = outer.read(inner_names[0])
    source_members = {}
    arrays = {}
    split_records = {}
    with zipfile.ZipFile(io.BytesIO(inner_bytes)) as source:
        if len(source.namelist()) != len(set(source.namelist())):
            raise ValueError("Duplicate source archive members")

        def member(relative):
            name = PREFIX + relative
            info = source.getinfo(name)
            if info.file_size > MAX_ARCHIVE_BYTES:
                raise ValueError("Source member exceeded the size bound")
            content = source.read(name)
            source_members[name] = {"bytes": len(content), "sha256": sha256(content)}
            return content

        readme = member("README.txt")
        (output / "UCI_HAR_README.txt").write_bytes(readme)
        for name in ["features.txt", "features_info.txt", "activity_labels.txt"]:
            (output / ("UCI_HAR_" + name)).write_bytes(member(name))
        activity_labels = {
            int(row.split()[0]): row.split()[1]
            for row in (output / "UCI_HAR_activity_labels.txt").read_text().splitlines()
        }
        for split in ["train", "test"]:
            features = np.loadtxt(
                io.BytesIO(member(f"{split}/X_{split}.txt")), dtype=np.float64
            ).astype("<f4")
            original_labels = np.loadtxt(
                io.BytesIO(member(f"{split}/y_{split}.txt")), dtype="<i8"
            )
            subjects = np.loadtxt(
                io.BytesIO(member(f"{split}/subject_{split}.txt")), dtype="<i8"
            )
            channels = [
                np.loadtxt(io.BytesIO(member(
                    f"{split}/Inertial Signals/{channel}_{split}.txt"
                )), dtype=np.float64).astype("<f4")
                for channel in CHANNELS
            ]
            signals = np.ascontiguousarray(np.stack(channels, axis=-1), dtype="<f4")
            rows = original_labels.size
            if features.shape != (rows, 561) or signals.shape != (rows, 128, 9):
                raise ValueError("Unexpected feature or inertial signal dimensions")
            if subjects.shape != (rows,) or set(np.unique(original_labels)) != set(activity_labels):
                raise ValueError("Subject or class alignment failed")
            arrays.update({
                f"signals_{split}": signals,
                f"features_{split}": np.ascontiguousarray(features),
                f"y_{split}": original_labels - 1,
                f"y_original_{split}": original_labels,
                f"subject_{split}": subjects,
            })
            split_records[split] = {
                "rows": rows,
                "subject_ids": np.unique(subjects).tolist(),
                "subject_counts": {
                    str(int(subject)): int(np.count_nonzero(subjects == subject))
                    for subject in np.unique(subjects)
                },
                "class_counts_original_labels": {
                    str(label): int(np.count_nonzero(original_labels == label))
                    for label in activity_labels
                },
            }
    train_ids, test_ids = [set(split_records[split]["subject_ids"]) for split in ["train", "test"]]
    if train_ids & test_ids or train_ids | test_ids != set(range(1, 31)):
        raise ValueError("The official split is not the expected disjoint set of 30 subjects")
    print(json.dumps({"stage": "official_split_verified", "outer_sha256": outer_hash,
                      "splits": split_records}), flush=True)
    package = output / "uci_har_official_v1.npz"
    package_partial = package.with_name(package.name + ".partial")
    array_records = {}
    with zipfile.ZipFile(package_partial, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as target:
        for name, array in sorted(arrays.items()):
            if not np.isfinite(array).all():
                raise ValueError(f"Non-finite source data in {name}")
            array = np.ascontiguousarray(array)
            buffer = io.BytesIO()
            np.save(buffer, array, allow_pickle=False)
            npy = buffer.getvalue()
            info = zipfile.ZipInfo(name + ".npy", date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            target.writestr(info, npy, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
            array_records[name] = {
                "shape": list(array.shape), "dtype": array.dtype.str,
                "order": "C", "bytes": array.nbytes,
                "array_bytes_sha256": sha256(array.tobytes(order="C")),
                "npy_sha256": sha256(npy),
                "minimum": float(array.min()), "maximum": float(array.max()),
                "finite": True,
            }
    os.replace(package_partial, package)
    manifest = {
        "schema": "hcsn.uci-har.official-data.v1",
        "status": "complete",
        "source": {
            "official_page": OFFICIAL_PAGE, "official_download": OFFICIAL_URL,
            "doi": "10.24432/C54S4K", "transport": transport,
            "outer_archive": {"bytes": archive.stat().st_size, "sha256": outer_hash,
                              "members": outer_inventory},
            "inner_archive": {"path": "UCI HAR Dataset.zip", "bytes": len(inner_bytes),
                              "sha256": sha256(inner_bytes)},
            "used_members": source_members,
            "license": {
                "official_current_page": "Creative Commons Attribution 4.0 International (CC BY 4.0)",
                "license_url": "https://creativecommons.org/licenses/by/4.0/",
                "archive_terms_preserved_in": "UCI_HAR_README.txt",
                "attribution": "Reyes-Ortiz, Anguita, Ghio, Oneto, and Parra (2013). Human Activity Recognition Using Smartphones. UCI Machine Learning Repository.",
            },
        },
        "preprocessing": {
            "rows": "Official order preserved; no shuffle, drop, deduplication, or imputation",
            "signals": "Parse official decimal text as float64, cast to little-endian float32; stack channel axis last",
            "signals_axis_order": ["official_window", "time_sample", "channel"],
            "channel_order": CHANNELS,
            "features": "Official 561 engineered features retained separately; never interpreted as 561 time steps",
            "labels": "y is source integer class minus one; y_original retains source classes 1..6",
            "activity_labels_original": activity_labels,
            "transforms_fit": [],
            "normalization_fit": False,
            "validation_subject_ids": None,
            "validation_selection_pending": True,
            "test_is_reserved": True,
            "subject_ids_disjoint": True,
            "floating_encoding": "Little-endian IEEE float32, contiguous C order",
            "portable_identity": "Shape, dtype, and array_bytes_sha256; ZIP compressor versions may affect package bytes",
        },
        "splits": split_records,
        "arrays": array_records,
        "package": {"file": package.name, "bytes": package.stat().st_size,
                    "sha256": file_hash(package)},
        "execution": {
            "script_sha256": file_hash(Path(__file__)),
            "python": platform.python_version(), "numpy": np.__version__,
            "zlib": zlib.ZLIB_RUNTIME_VERSION,
            "started_unix_seconds": started, "finished_unix_seconds": time.time(),
            "gpu_allocated": False, "training_performed": False,
        },
    }
    atomic_json(output / "dataset_manifest.json", manifest)
    print(json.dumps({"stage": "complete", "package": manifest["package"],
                      "inner_archive": manifest["source"]["inner_archive"],
                      "source_members_hashed": len(source_members)}), flush=True)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--expected-outer-sha256")
    arguments = parser.parse_args()
    prepare(arguments)


if __name__ == "__main__":
    main()
