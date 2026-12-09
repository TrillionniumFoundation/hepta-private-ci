"""Independently compare retained original generator arrays and media without Torch."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import tarfile
import wave

import numpy as np
from PIL import Image


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def file_identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": digest(raw)}


def identical(left, right):
    assert type(left) is type(right)
    if isinstance(left, np.ndarray):
        assert left.dtype == right.dtype and left.shape == right.shape
        assert left.tobytes() == right.tobytes()
    elif isinstance(left, dict):
        assert list(left) == list(right)
        for name in left:
            identical(left[name], right[name])
    elif isinstance(left, (tuple, list)):
        assert len(left) == len(right)
        for one, two in zip(left, right, strict=True):
            identical(one, two)
    else:
        assert left == right


def main():
    if not __debug__:
        raise RuntimeError("Run this evidence reader without Python -O; its exact checks must remain enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.package.resolve()
    original = root / "original-output"
    execution = json.loads((root / "CLOUD_EXECUTION.json").read_bytes())
    result = json.loads((original / "RESULT.json").read_bytes())
    package = json.loads((root / "PACKAGE.json").read_bytes())
    official = json.loads((root / "hepta-execution-manifest.json").read_bytes())
    assert execution["scientific_complete"] and execution["exit_code"] == 0
    assert result["qualification_complete"] and result["optimizer_updates"] == 0
    assert len(result["cases"]) == 15
    assert execution["source_manifest_sha256"] == package["source_manifest_sha256"]
    assert execution["payload_sha256"] == package["source_payload_sha256"]
    assert digest((root / "ENTRY.py").read_bytes()) == package["entry_sha256"]
    assert digest((root / "FROZEN_SOURCE.tar.xz").read_bytes()) == package["source_payload_sha256"]
    assert file_identity(root / "RAW_OUTPUT.tar.xz") == execution["raw_archive"]
    with tarfile.open(root / "FROZEN_SOURCE.tar.xz") as archive:
        sources = {member.name: archive.extractfile(member).read() for member in archive.getmembers()}
    source_manifest = json.loads(sources["SOURCE_MANIFEST.json"])
    assert digest(sources["SOURCE_MANIFEST.json"]) == package["source_manifest_sha256"]
    assert digest(sources["PLAN.json"]) == package["pre_registered_plan_sha256"]
    for name, expected in source_manifest["files"].items():
        assert {"bytes": len(sources[name]), "sha256": digest(sources[name])} == expected
    with tarfile.open(root / "RAW_OUTPUT.tar.xz") as archive:
        members = archive.getmembers()
        assert len(members) == len(execution["files"])
        assert {item.name for item in members} == set(execution["files"])
        for member in members:
            raw = archive.extractfile(member).read()
            assert (original / member.name).read_bytes() == raw
            assert {"bytes": len(raw), "sha256": digest(raw)} == execution["files"][member.name]
    for item in official["files"]:
        assert file_identity(root / item["path"]) == {key: item[key] for key in ("bytes", "sha256")}

    def relocated(reference):
        parts = PurePosixPath(reference).parts
        assert parts.count("generator-evidence") == 1 and ".." not in parts
        relative = PurePosixPath(*parts[parts.index("generator-evidence"):]).as_posix()
        assert relative in execution["files"] or any(name.startswith(relative + "/") for name in execution["files"])
        return original / relative

    cache, array_count = {}, 0

    def tree(npz_path):
        nonlocal array_count
        npz_path = Path(npz_path)
        if npz_path in cache:
            return cache[npz_path]
        structure = json.loads(npz_path.with_suffix(".json").read_bytes())
        with np.load(npz_path, allow_pickle=False) as data:
            arrays = {name: data[name].copy() for name in data.files}
        assert all(value.dtype.kind in "bifu" for value in arrays.values())
        used = []

        def decode(node):
            assert type(node) is dict and len(node) == 1
            if "tensor" in node:
                used.append(node["tensor"])
                return arrays[node["tensor"]]
            if "dict" in node:
                pairs = node["dict"]
                assert len({key for key, _ in pairs}) == len(pairs)
                return {key: decode(value) for key, value in pairs}
            if "tuple" in node:
                return tuple(decode(value) for value in node["tuple"])
            if "list" in node:
                return [decode(value) for value in node["list"]]
            assert "scalar" in node
            value = node["scalar"]
            assert value is None or type(value) in (str, bool, float, int)
            return value

        restored = decode(structure)
        assert len(used) == len(set(used)) and set(used) == set(arrays)
        array_count += len(arrays)
        cache[npz_path] = restored
        return restored

    def receipt_tree(receipt):
        path = relocated(receipt["npz"])
        schema = relocated(receipt["schema"])
        assert file_identity(path)["sha256"] == receipt["npz_sha256"]
        assert file_identity(schema)["sha256"] == receipt["schema_sha256"]
        assert path.with_suffix(".json") == schema
        return tree(path)

    for path in (original / "generator-evidence").rglob("*.npz"):
        tree(path)
    modes = [row for row in result["cases"] if row["case"] == "actual_joint_generator_mode_parity"]
    assert len(modes) == 4
    base = [receipt_tree(row) for row in modes[0]["original_primals"]]
    for mode in modes[1:]:
        identical(base, [receipt_tree(row) for row in mode["original_primals"]])
    direct = next(row for row in result["cases"] if row["case"] == "original_direct_forward_complete_parity")
    identical(base, [receipt_tree(row) for row in direct["original_results"]])
    grad_case = next(row for row in result["cases"] if row["case"] == "original_complete_generator_gradient_parity")
    direct_grad = receipt_tree(grad_case["gradients"]["original"])
    owner_grad = receipt_tree(grad_case["gradients"]["owner"])
    gated_grad = receipt_tree(grad_case["gradients"]["gated"])
    identical(direct_grad, owner_grad)
    active = {name: value for name, value in direct_grad.items() if value is not None}
    absent = [name for name, value in direct_grad.items() if value is None]
    assert list(active) == grad_case["explicit_gate_mask"]
    assert absent == grad_case["actually_unused_parameters"]
    assert len(direct_grad) == grad_case["parameter_blocks"]
    assert all(np.isfinite(value).all() for value in active.values())
    identical(active, gated_grad)
    representations = [receipt_tree(row) for row in grad_case["original_gradient_results"]]
    for mode in modes:
        if mode["original_representations"]:
            identical(representations, [receipt_tree(row) for row in mode["original_representations"]])
    media = []
    base_directory = relocated(modes[0]["media"]["directory"])
    media_files = {"image": "image.png", "audio": "audio.wav", "video": "video.apng", "text": "text.txt"}
    for mode in modes:
        directory = relocated(mode["media"]["directory"])
        assert set(mode["media"]["files"]) == set(media_files)
        for modality, expected_sha in mode["media"]["files"].items():
            name = media_files[modality]
            raw = (directory / name).read_bytes()
            assert digest(raw) == expected_sha
            assert raw == (base_directory / name).read_bytes()
    for path in sorted(base_directory.iterdir()):
        row = {"name": path.name, **file_identity(path)}
        if path.suffix in (".png", ".apng"):
            with Image.open(path) as picture:
                picture.load()
                row.update(format=picture.format, mode=picture.mode, size=list(picture.size), frames=picture.n_frames)
        elif path.suffix == ".wav":
            with wave.open(str(path), "rb") as sound:
                row.update(channels=sound.getnchannels(), sample_width=sound.getsampwidth(),
                           frame_rate=sound.getframerate(), frames=sound.getnframes())
        elif path.suffix == ".txt":
            row["literal_text"] = path.read_text()
        media.append(row)
    report = {"schema": "hepta.generator.original-output-independent-readback.v1",
              "result_sha256": file_identity(original / "RESULT.json")["sha256"],
              "source_manifest_sha256": package["source_manifest_sha256"],
              "pre_registered_plan_sha256": package["pre_registered_plan_sha256"],
              "execution_manifest_sha256": file_identity(root / "hepta-execution-manifest.json")["sha256"],
              "all_archive_files_verified": len(execution["files"]),
              "all_retained_npz_checked": len(cache), "all_retained_arrays_checked": array_count,
              "parameter_blocks": len(direct_grad), "active_gradient_blocks": len(active),
              "active_gradient_scalars": sum(value.size for value in active.values()),
              "actually_unused_parameters": absent, "all_direct_owner_gated_gradients_bitwise_equal": True,
              "all_four_mode_complete_primals_and_media_bitwise_equal": True,
              "original_direct_complete_payload_and_gradient_representation_parity": True,
              "sample_media": media, "numpy": np.__version__,
              "scientific_random_draws": 0, "neural_reexecution": False, "optimizer_updates": 0,
              "totality_or_unbiased_gradient_proof": False, "semantic_efficacy_claim": False}
    with args.output.open("x") as handle:
        json.dump(report, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
