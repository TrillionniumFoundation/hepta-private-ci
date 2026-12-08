"""Fixed head fitting rule for both observer arms; no oracle-result or future reads."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from observation import RIDGE, MESH


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fit(feature, target):
    began = time.perf_counter()
    scale = np.maximum(np.sqrt(np.mean(feature ** 2, axis=(0, 1, 2))), 1e-12)
    normalized = feature / scale
    x = normalized.reshape(-1, 26)
    y = np.concatenate((target, target), axis=0).reshape(-1, 4)
    mesh = (normalized[0] - normalized[1]).reshape(-1, 26)
    a = np.vstack((x / np.sqrt(len(x)), np.sqrt(RIDGE) * np.eye(26), np.sqrt(MESH / len(mesh)) * mesh))
    b = np.vstack((y / np.sqrt(len(y)), np.zeros((26 + len(mesh), 4))))
    weight, _, rank, singular = np.linalg.lstsq(a, b, rcond=None)
    if rank != 26 or not np.isfinite(weight).all():
        raise ArithmeticError("regularized_predictive_head_not_full_rank")
    error = a @ weight - b
    stationarity = float(abs(a.T @ error).max())
    predictions = normalized @ weight
    errors = np.mean((predictions - target[None]) ** 2, axis=(1, 2))
    return weight, scale, predictions, {"seconds": time.perf_counter() - began,
        "head_shape": list(weight.shape), "fitted_parameters": int(weight.size),
        "augmented_design_shape": list(a.shape), "rank": int(rank), "singular_values": singular.tolist(),
        "augmented_condition": float(singular[0] / singular[-1]), "stationarity_linf": stationarity,
        "train_mse_by_view_output": errors.tolist(),
        "train_mesh_mse_by_output": np.mean((predictions[0] - predictions[1]) ** 2, axis=(0, 1)).tolist()}


def run(args):
    began = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=False)
    manifest = json.loads((args.source / "MANIFEST.json").read_text())
    for name in ("TRAIN.npz", "INPUT_SEAL.json", "RESULTS.json", "FIXED_PROJECTION.npy"):
        if digest(args.source / name) != manifest[name]:
            raise ValueError("sealed_TRAIN_artifact:" + name)
    source = json.loads((args.source / "RESULTS.json").read_text())
    if source["future_generated"]:
        raise ValueError("fitting_requires_TRAIN_only_source")
    arrays, rows = {}, []
    with np.load(args.source / "TRAIN.npz", allow_pickle=False) as data:
        arrays["fixed_projection"] = data["fixed_projection"].copy()
        for stream in source["records"]:
            seed = stream["seed"]
            keys = sorted({"__".join(c["id"].split("__")[:2]) for c in stream["contexts"]})
            for model in keys:
                prefix = f"{seed}__{model}"
                output_scale = data[prefix + "__0.025__output_scale"]
                if not np.array_equal(output_scale, data[prefix + "__0.0125__output_scale"]):
                    raise ValueError("paired_output_scale")
                target = data[f"{seed}__target_10"] / output_scale
                arrays[prefix + "__output_scale"] = output_scale.copy()
                for representation in ("legacy", "fixed"):
                    feature = np.asarray([data[prefix + f"__{dt}__" + representation] for dt in ("0.025", "0.0125")])
                    weight, scale, prediction, row = fit(feature, target)
                    name = prefix + "__" + representation
                    arrays[name + "__weights"], arrays[name + "__scale"] = weight, scale
                    arrays[name + "__train_prediction"] = prediction
                    rows.append({"seed": seed, "model": model, "representation": representation, **row})
    np.savez_compressed(args.output / "HEADS.npz", **arrays)
    result = {"schema": "hepta.frozen-observability-heads.v1", "rows": rows,
        "source_manifest_sha256": digest(args.source / "MANIFEST.json"), "new_predictive_head_fits": len(rows),
        "ridge_coefficient": RIDGE, "mesh_coefficient": MESH, "fitted_projection_parameters": 0,
        "original_capability_retention": "NOT_ASSESSED", "adoption": "HOLD",
        "projection_seed_selected_on_targets": False, "future_generated": False, "oracle_result_read": False,
        "script_sha256": digest(Path(__file__)), "rule_sha256": digest(Path(__file__).with_name("observation.py")),
        "seconds": time.perf_counter() - began, "inner_fit_seconds": sum(x["seconds"] for x in rows),
        "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    (args.output / "RESULTS.json").write_text(json.dumps(result, indent=2) + "\n")
    (args.output / "HEAD_SEAL.json").write_text(json.dumps({
        "source_manifest_sha256": result["source_manifest_sha256"],
        "head_artifact_sha256": digest(args.output / "HEADS.npz"),
        "fixed_projection_file_sha256": manifest["FIXED_PROJECTION.npy"],
        "source_state_checkpoints": {str(s["seed"]): s["train_end_full_checkpoint"] for s in source["records"]},
        "source_input_seal_sha256": manifest["INPUT_SEAL.json"], "future_exposed": False,
        "source_sha256": {n: digest(Path(__file__).with_name(n)) for n in ("fit_heads.py", "observation.py", "PROTOCOL.md")}}, indent=2) + "\n")
    (args.output / "MANIFEST.json").write_text(json.dumps({p.name: digest(p) for p in args.output.iterdir() if p.is_file()}) + "\n")
    print(json.dumps({"fits": len(rows), "seconds": result["seconds"], "rows": rows}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("source", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    run(parser.parse_args())
