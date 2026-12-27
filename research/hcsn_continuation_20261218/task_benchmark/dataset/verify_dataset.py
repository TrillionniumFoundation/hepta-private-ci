"""Check package bytes, subject isolation, and sampled raw-text alignment."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile

import numpy as np


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify(dataset_dir, cache_dir):
    manifest = json.loads((dataset_dir / "dataset_manifest.json").read_text())
    split = json.loads((dataset_dir / "subject_split.json").read_text())
    package = dataset_dir / manifest["package"]["file"]
    assert digest(package.read_bytes()) == manifest["package"]["sha256"]
    arrays = dict(np.load(package, allow_pickle=False))
    assert set(arrays) == set(manifest["arrays"])
    for name, array in arrays.items():
        expected = manifest["arrays"][name]
        assert array.shape == tuple(expected["shape"])
        assert array.dtype.str == expected["dtype"]
        assert np.isfinite(array).all()
        assert digest(array.tobytes(order="C")) == expected["array_bytes_sha256"]
    train_subjects = np.unique(arrays["subject_train"]).tolist()
    validation_subjects = [subject for index, subject in enumerate(train_subjects) if index % 5 == 4]
    assert validation_subjects == split["validation_subject_ids"]
    assert sorted(set(train_subjects) - set(validation_subjects)) == split["training_subject_ids"]
    assert np.unique(arrays["subject_test"]).tolist() == split["test_subject_ids"]
    assert not set(train_subjects) & set(split["test_subject_ids"])
    for name, selected in [("training", split["training_subject_ids"]), ("validation", validation_subjects)]:
        indices = np.flatnonzero(np.isin(arrays["subject_train"], selected)).astype("<i8")
        assert indices.size == split["subsets"][name]["windows"]
        assert digest(indices.tobytes()) == split["subsets"][name]["official_train_indices_sha256"]
    outer_bytes = (cache_dir / "uci_har_official_outer.zip").read_bytes()
    assert digest(outer_bytes) == manifest["source"]["outer_archive"]["sha256"]
    with zipfile.ZipFile(io.BytesIO(outer_bytes)) as outer:
        inner_bytes = outer.read("UCI HAR Dataset.zip")
    assert digest(inner_bytes) == manifest["source"]["inner_archive"]["sha256"]
    compared_scalars = 0
    with zipfile.ZipFile(io.BytesIO(inner_bytes)) as inner:
        for member, expected in manifest["source"]["used_members"].items():
            raw = inner.read(member)
            assert len(raw) == expected["bytes"] and digest(raw) == expected["sha256"]
        for official_split in ["train", "test"]:
            prefix = f"UCI HAR Dataset/{official_split}/"
            row_count = arrays[f"y_{official_split}"].size
            sample_rows = [0, row_count // 2, row_count - 1]
            for kind in ["y", "subject"]:
                raw = inner.read(f"{prefix}{kind}_{official_split}.txt")
                values = np.array([int(value) for value in raw.split()], dtype="<i8")
                key = f"y_original_{official_split}" if kind == "y" else f"subject_{official_split}"
                assert np.array_equal(values, arrays[key])
                if kind == "y":
                    assert np.array_equal(values - 1, arrays[f"y_{official_split}"])
            for channel_index, channel in enumerate(manifest["preprocessing"]["channel_order"]):
                lines = inner.read(f"{prefix}Inertial Signals/{channel}_{official_split}.txt").splitlines()
                for row in sample_rows:
                    cells = lines[row].split()
                    for time_index in [0, 1, 63, 64, 127]:
                        expected = np.float32(float(cells[time_index]))
                        assert expected == arrays[f"signals_{official_split}"][row, time_index, channel_index]
                        compared_scalars += 1
            lines = inner.read(f"{prefix}X_{official_split}.txt").splitlines()
            for row in sample_rows:
                cells = lines[row].split()
                for feature in [0, 280, 560]:
                    assert np.float32(float(cells[feature])) == arrays[f"features_{official_split}"][row, feature]
                    compared_scalars += 1
    cross_runtime = None
    remote_path = dataset_dir / "runtime_manifest_rog.json"
    if remote_path.exists():
        remote = json.loads(remote_path.read_text())
        assert remote["source"]["outer_archive"]["sha256"] == manifest["source"]["outer_archive"]["sha256"]
        assert remote["source"]["inner_archive"] == manifest["source"]["inner_archive"]
        assert remote["source"]["used_members"] == manifest["source"]["used_members"]
        assert remote["arrays"] == manifest["arrays"]
        assert remote["splits"] == manifest["splits"]
        cross_runtime = {
            "all_array_records_equal": True,
            "all_source_member_hashes_equal": True,
            "package_bytes_equal": remote["package"]["sha256"] == manifest["package"]["sha256"],
            "local_environment": manifest["execution"],
            "runtime_environment": remote["execution"],
        }
    result = {
        "schema": "hcsn.uci-har.integrity.v1", "passed": True,
        "package_sha256": manifest["package"]["sha256"],
        "arrays_verified": len(arrays),
        "source_members_verified": len(manifest["source"]["used_members"]),
        "independent_text_cell_comparisons": compared_scalars,
        "all_labels_and_subjects_reparsed": True,
        "subject_partition_verified": True,
        "normalization_fitted": False,
        "cross_runtime": cross_runtime,
        "verifier_sha256": digest(Path(__file__).read_bytes()),
    }
    (dataset_dir / "dataset_integrity.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-dir", type=Path, required=True)
    parser.add_argument("--cache-dir", type=Path, required=True)
    arguments = parser.parse_args()
    verify(arguments.dataset_dir, arguments.cache_dir)
