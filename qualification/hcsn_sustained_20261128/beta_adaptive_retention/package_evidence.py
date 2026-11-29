"""Preserve existing experiment bytes as bounded, independently readable ZIPs.

This is packaging only. It does not train, select a gain, or score any model.
Original containers remain SHA-pinned; the logical head packages preserve each
complete .npy payload. Fresh and prepared containers must already be identical.
"""

import argparse
import hashlib
import json
from pathlib import Path
import zipfile


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def encode(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def package(destination, name, members, details):
    manifest = {"schema": "hepta.beta-evidence-logical-package.v1", **details,
                "members": {key: identity(data) for key, data in members.items()}}
    members = {**members, "PACKAGE_MANIFEST.json": encode(manifest)}
    target = destination / name
    with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED,
                         compresslevel=9) as archive:
        for key, data in sorted(members.items()):
            info = zipfile.ZipInfo(key, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compresslevel=9)
    result = identity(target.read_bytes())
    assert result["bytes"] < 512000, (target, result)
    return {**result, "kind": details["kind"], "members": len(members),
            "manifest_sha256": hashlib.sha256(members["PACKAGE_MANIFEST.json"]).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    root = args.root
    parent = root.parent
    output = root / "publication"
    output.mkdir(exist_ok=False)
    original = json.loads((root / "MANIFEST.json").read_bytes())
    for relative, expected in original["files"].items():
        assert identity((root / relative).read_bytes()) == expected, relative
    protocol = json.loads((root / "PROTOCOL.json").read_bytes())
    packages = {}
    for seed in protocol["seeds"]:
        for arm in protocol["arms"]:
            relative = f"prepared/{arm}-{seed}.npz"
            fresh = f"timing/{arm}-{seed}/HEADS.npz"
            first, second = (root / relative).read_bytes(), (root / fresh).read_bytes()
            assert first == second, (relative, fresh)
            with zipfile.ZipFile(root / relative) as archive:
                assert archive.namelist() == [f"s{i}.npy" for i in range(6)]
                for start in (0, 3):
                    name = f"heads-{arm}-{seed}-stages-{start + 1}-{start + 3}.zip"
                    members = {f"s{i}.npy": archive.read(f"s{i}.npy")
                               for i in range(start, start + 3)}
                    details = {"kind": "three-complete-stage-tensors", "arm": arm,
                               "seed": seed, "stage_indices_zero_based": list(range(start, start + 3)),
                               "prepared_container": {"path": relative, **identity(first)},
                               "fresh_container": {"path": fresh, **identity(second)},
                               "prepared_and_fresh_containers_identical": True,
                               "format": "NumPy .npy payloads copied byte-for-byte from original .npz"}
                    packages[name] = package(output, name, members, details)
        members = {}
        for arm in protocol["arms"]:
            prefix = f"timing/{arm}-{seed}"
            for suffix in (".PROCESS.json", ".stderr", ".stdout", "/CHILD_RESULT.json", "/DEV_TRACE.json"):
                relative = prefix + suffix
                members[relative] = (root / relative).read_bytes()
        name = f"raw-processes-seed-{seed}.zip"
        packages[name] = package(output, name, members,
                                 {"kind": "complete-four-arm-process-receipts", "seed": seed})
    members = {}
    for filename in ("MANIFEST.json", "ACTOR_ALIGNMENT.json", "PREPARE_PROCESS.json",
                     "EVALUATE_PROCESS.json", "TIMING_PROCESS.json", "prepare.stdout", "prepare.stderr",
                     "evaluate.stdout", "evaluate.stderr", "timing.stdout", "timing.stderr",
                     "prepared/SELECTION_PIN.json"):
        members[filename] = (root / filename).read_bytes()
    packages["raw-controllers.zip"] = package(output, "raw-controllers.zip", members,
                                               {"kind": "complete-controller-receipts-and-original-manifest"})
    for category in ("source_sha256", "seal_sha256"):
        members = {}
        for relative, expected in protocol[category].items():
            data = (parent / relative).read_bytes()
            assert hashlib.sha256(data).hexdigest() == expected, relative
            members[relative] = data
        name = "original-" + category.split("_")[0] + ".zip"
        packages[name] = package(output, name, members, {"kind": "original-" + category})
    members = {}
    for relative in ("hcsn-rls-edit-1140569/matched_mu.py", "hcsn-cremad-e0bf-20261127/src/encoder.py",
                     "hcsn-cremad-e0bf-20261127/src/hcsn_temporal.py"):
        members[relative] = (parent / relative).read_bytes()
    for seed in protocol["seeds"]:
        for suffix in (f"hcsn-rls-edit-1140569/run/{seed}/held.json",
                       f"hcsn-sustained-1140569/whole_edit/full_bp-{seed}/summary.json"):
            path = parent / suffix
            if path.is_file():
                members[suffix] = path.read_bytes()
    packages["original-input-metadata.zip"] = package(output, "original-input-metadata.zip", members,
                                                       {"kind": "original-native-input-sources-and-metadata"})
    result = {"schema": "hepta.beta-retention-publication-packages.v1",
              "source_experiment_manifest": identity((root / "MANIFEST.json").read_bytes()),
              "full_archive": {"path": str(root.with_suffix(".tar.gz")),
                               **identity(root.with_suffix(".tar.gz").read_bytes())},
              "blob_limit_bytes": 512000, "all_packages_under_limit": True,
              "scientific_goal_closed": False, "packages": packages}
    (output / "PACKAGES.json").write_bytes(encode(result))
    print(json.dumps({"packages": len(packages), "total_bytes": sum(p["bytes"] for p in packages.values()),
                      "largest_bytes": max(p["bytes"] for p in packages.values()),
                      "index": identity((output / "PACKAGES.json").read_bytes())}), flush=True)


if __name__ == "__main__":
    main()
