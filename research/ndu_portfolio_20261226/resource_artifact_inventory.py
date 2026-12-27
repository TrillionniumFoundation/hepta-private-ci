"""Inspect pinned, already retrievable Git artifacts; never execute model code."""

import argparse
import ast
import collections
import hashlib
import io
import json
from pathlib import Path
import subprocess
import zipfile

import numpy as np

SNAPSHOT = "7d005e3801343c6b154477c6ffb9909d0a495109"
PREFIX = "research/ndu_continuation_20261223/"
NATURAL = "research/ndu_natural_p16_20261223/"
ARCHIVE = PREFIX + "evidence/confirmation/confirmation_results.zip"
EXPECTED_ARCHIVE = "fb65bafe5905fddebe487cb5bf810bef3347a7f9381cd57ebefc4b0bec7f6264"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git_bytes(repo, path):
    identity = SNAPSHOT + ":" + path
    size = int(subprocess.check_output(["git", "-C", str(repo), "cat-file", "-s", identity]))
    if size > 16 * 1024 * 1024:
        raise ValueError("Inspection size cap exceeded")
    data = subprocess.check_output(["git", "-C", str(repo), "show", identity])
    if len(data) != size:
        raise ValueError("Git object size mismatch")
    return data


def inspect(repo):
    raw = git_bytes(repo, ARCHIVE)
    if sha(raw) != EXPECTED_ARCHIVE:
        raise ValueError("Pinned confirmation archive differs")
    archive = zipfile.ZipFile(io.BytesIO(raw))
    names = archive.namelist()
    if len(names) != len(set(names)) or any(Path(n).is_absolute() or ".." in Path(n).parts for n in names):
        raise ValueError("Ambiguous archive members")
    manifest = json.loads(archive.read("FILE_MANIFEST.json"))["files"]
    if set(names) != set(manifest) | {"FILE_MANIFEST.json"}:
        raise ValueError("Manifest membership differs")
    for name, expected in manifest.items():
        data = archive.read(name)
        if len(data) != expected["bytes"] or sha(data) != expected["sha256"]:
            raise ValueError("Manifest identity differs: " + name)

    # Parse the declared shape dictionary without importing or executing source.
    source = archive.read("source/numpy_model.py")
    tree = ast.parse(source)
    layers = next(ast.literal_eval(node.value) for node in tree.body
                  if isinstance(node, ast.Assign)
                  and any(isinstance(t, ast.Name) and t.id == "_LAYER_SHAPES" for t in node.targets))
    expected_arrays = {}
    for name, shape in layers.items():
        expected_arrays[name + ".weight"] = tuple(shape)
        expected_arrays[name + ".bias"] = (shape[0],)
    checkpoints = []
    for seed in (1103, 2207, 3301):
        member = f"old_bundle/run/training/seed_{seed}/joint.npz"
        with np.load(io.BytesIO(archive.read(member)), allow_pickle=False) as arrays:
            if set(arrays.files) != set(expected_arrays):
                raise ValueError("Checkpoint tensor names differ")
            for key, shape in expected_arrays.items():
                value = arrays[key]
                if value.shape != shape or value.dtype != np.float32 or not np.isfinite(value).all():
                    raise ValueError("Invalid checkpoint array: " + key)
            checkpoints.append({"seed": seed, "member": member, **manifest[member],
                                "tensor_count": len(arrays.files),
                                "scalar_count": sum(arrays[k].size for k in arrays.files),
                                "all_finite_F32": True})

    data_shapes, ids = {}, {}
    for split in ("train", "validation", "test"):
        name = f"old_bundle/data/{split}.npz" if split == "train" else f"old_bundle/data/{split}_inputs.npz"
        with np.load(io.BytesIO(archive.read(name)), allow_pickle=False) as arrays:
            ids[split] = set(arrays["id"].tolist())
            data_shapes[split] = {key: list(arrays[key].shape) for key in arrays.files}
            if len(ids[split]) != len(arrays["id"]):
                raise ValueError("Duplicate old row ID")
    if any(ids[a] & ids[b] for a, b in (("train", "validation"), ("train", "test"), ("validation", "test"))):
        raise ValueError("Old split IDs overlap")
    if set.union(*ids.values()) != set(range(1797)):
        raise ValueError("Old population is incomplete")
    training_split = json.loads(archive.read("v2_selection/training_split.json"))
    child, root = set(training_split["child_ids"]), set(training_split["root_ids"])
    if child & root or child | root != ids["train"] or (len(child), len(root)) != (539, 539):
        raise ValueError("Continuation training split differs")
    seal = json.loads(archive.read("v2_selection/SELECTION_FIXED_BEFORE_TEST.json"))
    for field, member in (("policies_sha256", "v2_selection/policies.json"),
                          ("training_split_sha256", "v2_selection/training_split.json")):
        if seal[field] != sha(archive.read(member)):
            raise ValueError("Selection seal mismatch")

    inputs_raw = git_bytes(repo, NATURAL + "NATURAL_INPUTS.json")
    inputs = json.loads(inputs_raw)
    groups = {}
    for row in inputs["inputs"]:
        groups.setdefault(row["experimental_split"], set()).add(row["participant_id"])
    e64 = json.loads(git_bytes(repo, NATURAL + "e64_verification/evidence/first_run/AUDIT_SUMMARY.json"))
    p16 = json.loads(git_bytes(repo, NATURAL + "evidence/P16_STATUS_SUMMARY.json"))
    v2_raw = git_bytes(repo, PREFIX + "evidence/v2/continuation_results.zip")
    return {
        "schema": "hepta.ndu.resource-model-artifact-inspection.v1",
        "snapshot": SNAPSHOT,
        "inspection_scope": "Actual public Git archive bytes and arrays; no inference, fitting, new data, cloud execution or private natural media reads",
        "confirmation_archive": {"path": ARCHIVE, "bytes": len(raw), "sha256": sha(raw),
                                 "members": len(names), "manifest_members_verified": len(manifest)},
        "v2_archive": {"path": PREFIX + "evidence/v2/continuation_results.zip", "bytes": len(v2_raw), "sha256": sha(v2_raw)},
        "checkpoint_layout": {key: list(value) for key, value in expected_arrays.items()},
        "checkpoints": checkpoints,
        "generator_source": {"member": "source/numpy_model.py", "bytes": len(source), "sha256": sha(source)},
        "old_data_shapes": data_shapes,
        "old_split_identity": {"train": len(ids["train"]), "validation": len(ids["validation"]),
                               "test": len(ids["test"]), "row_ID_disjoint": True,
                               "row_ID_union": 1797, "writer_independent_claimed": False},
        "continuation_training_split": {"child": len(child), "root": len(root), "disjoint": True,
                                        "sha256": seal["training_split_sha256"]},
        "sealed_old_policy": {"member": "v2_selection/policies.json", "bytes": manifest["v2_selection/policies.json"]["bytes"],
                              "sha256": seal["policies_sha256"], "seal_verified": True},
        "confirmation_source_relation": json.loads(archive.read("SOURCE_RELATION_PASSED.json")),
        "historical_environment": json.loads(archive.read("environment.json")),
        "natural_fixed_inputs": {"manifest_sha256": sha(inputs_raw), "contexts": len(inputs["inputs"]),
                                 "split_counts": dict(collections.Counter(r["experimental_split"] for r in inputs["inputs"])),
                                 "participants": len(set.union(*groups.values())),
                                 "train_eval_participant_overlap": len(groups["train"] & groups["eval"]),
                                 "original_video_bytes": inputs["total_bytes"]},
        "historical_P16": {key: p16[key] for key in ("preparation_completed", "decoded_contexts", "retained_output_files", "retained_output_bytes", "native_encoder_forwards_in_preparation", "training_executed_by_preparation")},
        "historical_E64": {key: e64[key] for key in ("actual_forwards", "contexts", "archive_bytes", "archive_sha256", "original_members_verified", "uncompressed_bytes", "model_revision", "parameters_reported", "unit_embeddings_shape_per_packet", "training_executed", "semantic_quality_or_portfolio_gain_established")},
        "natural_original_bytes_read_in_this_inspection": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("resource_model_evidence.json"))
    args = parser.parse_args()
    result = inspect(args.repository)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "checkpoint_count": len(result["checkpoints"]),
                      "verified_manifest_members": result["confirmation_archive"]["manifest_members_verified"]}))
