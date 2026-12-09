"""Verify downloaded cloud bytes without importing the scientific implementation."""

import argparse
import hashlib
import json
from pathlib import Path
import tarfile

import numpy as np


def sha(data):
    return hashlib.sha256(data).hexdigest()


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": sha(raw)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.package.resolve()
    execution = json.loads((root / "CLOUD_EXECUTION.json").read_bytes())
    result = json.loads((root / "original-output/RESULT.json").read_bytes())
    manifest = json.loads((root / "hepta-execution-manifest.json").read_bytes())
    package = json.loads((root / "PACKAGE.json").read_bytes())
    assert execution["scientific_complete"] and execution["exit_code"] == 0
    assert result["status"] == "complete" and result["optimizer_updates"] == 0
    assert execution["source_manifest_sha256"] == package["source_manifest_sha256"]
    assert execution["payload_sha256"] == package["source_payload_sha256"]
    assert identity(root / "RAW_OUTPUT.tar.xz") == execution["raw_archive"]
    assert sha((root / "FROZEN_SOURCE.tar.xz").read_bytes()) == package["source_payload_sha256"]
    with tarfile.open(root / "FROZEN_SOURCE.tar.xz") as archive:
        source = {member.name: archive.extractfile(member).read() for member in archive.getmembers()}
    with tarfile.open(root / "RAW_OUTPUT.tar.xz") as archive:
        members = {member.name: archive.extractfile(member).read() for member in archive.getmembers()}
    assert set(members) == set(execution["files"])
    for name, expected in execution["files"].items():
        actual = (root / "original-output" / name).read_bytes()
        assert actual == members[name]
        assert {"bytes": len(actual), "sha256": sha(actual)} == expected
    checked = []
    for item in manifest["files"]:
        name = item["path"]
        if name.startswith("f5db-source/"):
            data = source[name.removeprefix("f5db-source/")]
        elif name.startswith("f5db-result/"):
            data = members[name.removeprefix("f5db-result/")]
        else:
            data = (root / name).read_bytes()
        assert {"bytes": len(data), "sha256": sha(data)} == {k: item[k] for k in ("bytes", "sha256")}
        checked.append(name)
    arrays = {}
    for row in result["primal_records"]:
        path = root / "original-output/primals" / row["file"]
        assert identity(path)["sha256"] == row["file_sha256"]
        with np.load(path, allow_pickle=False) as original:
            values = {name: original[name] for name in original.files}
        assert len(values) == row["arrays"]
        assert all(value.dtype.kind in "bifu" for value in values.values())
        assert all(np.isfinite(value).all() for value in values.values())
        arrays[row["file"]] = values
    # Independently compare retained equal-primal groups; no reexecution or Torch.
    groups = {}
    for row in result["primal_records"]:
        groups.setdefault(row["primal_sha256"], []).append(row["file"])
    for names in groups.values():
        first = arrays[names[0]]
        for name in names[1:]:
            other = arrays[name]
            assert set(other) == set(first)
            for key, expected in first.items():
                actual = other[key]
                assert actual.dtype == expected.dtype and actual.shape == expected.shape
                assert actual.tobytes() == expected.tobytes()
    report = {"schema": "hepta.common-primal.download-independent-readback.v1",
              "source_manifest_sha256": package["source_manifest_sha256"],
              "execution_manifest_sha256": identity(root / "hepta-execution-manifest.json")["sha256"],
              "result_sha256": identity(root / "original-output/RESULT.json")["sha256"],
              "all_execution_manifest_files_checked": len(checked),
              "all_archived_output_files_checked": len(members),
              "all_primal_files_checked": len(arrays),
              "all_primal_arrays_checked": sum(len(values) for values in arrays.values()),
              "equal_primal_groups_checked": len(groups),
              "source_and_original_output_bytes_match_cloud_manifest": True,
              "retained_primals_loaded_without_pickle": True,
              "retained_equal_primal_groups_bitwise_equal": True,
              "gradient_tensors_retained": False,
              "gradient_bitwise_parity_scope": "asserted by frozen actual cloud program; not independently recomputed from saved gradients",
              "neural_reexecution": False, "scientific_random_draws": 0,
              "optimizer_updates": 0, "numpy": np.__version__}
    with args.output.open("x") as handle:
        json.dump(report, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
