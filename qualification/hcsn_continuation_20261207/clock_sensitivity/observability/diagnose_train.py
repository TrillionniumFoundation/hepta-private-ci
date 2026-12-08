"""Nested, target-informed TRAIN projections; never a future model selector."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import time

import numpy as np


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def project(design, target):
    began = time.perf_counter()
    x = design.reshape(-1, design.shape[-1])
    y = target.reshape(-1, 4)
    scale = np.maximum(np.sqrt(np.mean(x ** 2, axis=0)), 1e-12)
    x = x / scale
    left, singular, _ = np.linalg.svd(x, full_matrices=False)
    threshold = max(x.shape) * np.finfo(np.float64).eps * singular[0]
    keep = singular > threshold
    basis = left[:, keep]
    prediction = basis @ (basis.T @ y)
    residual = y - prediction
    orthogonality = float(abs(basis.T @ residual).max())
    if not np.isfinite(prediction).all() or orthogonality > 2e-10:
        raise ArithmeticError("finite_TRAIN_projection_orthogonality")
    energy = np.mean(y ** 2, axis=0)
    error = np.mean(residual ** 2, axis=0)
    rank = int(keep.sum())
    return {"shape": list(x.shape), "rank": rank, "threshold": float(threshold),
        "sample_rows": len(x), "feature_columns": x.shape[1], "residual_degrees_of_freedom": len(x) - rank,
        "residual_row_fraction": float((len(x) - rank) / len(x)),
        "column_count_at_least_sample_rows": x.shape[1] >= len(x), "saturated_row_rank": rank == len(x),
        "singular_values": singular.tolist(), "feature_scale": scale.tolist(),
        "orthogonality_maximum": orthogonality, "mse_per_output": error.tolist(),
        "nmse_per_family": {"linear_filter": float(error[:2].mean() / energy[:2].mean()),
                            "nonlinear_coupled_flow": float(error[2:].mean() / energy[2:].mean())},
        "seconds": time.perf_counter() - began}, prediction, basis


def run(args):
    began = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=False)
    manifest = json.loads((args.source / "MANIFEST.json").read_text())
    for name in ("TRAIN.npz", "INPUT_SEAL.json", "RESULTS.json", "FIXED_PROJECTION.npy"):
        if digest(args.source / name) != manifest[name]:
            raise ValueError("sealed_TRAIN_artifact:" + name)
    source = json.loads((args.source / "RESULTS.json").read_text())
    if source["future_generated"]:
        raise ValueError("diagnostic_requires_TRAIN_only_source")
    rows, saved, nested = [], {}, []
    with np.load(args.source / "TRAIN.npz", allow_pickle=False) as data:
        for stream in source["records"]:
            seed = stream["seed"]
            keys = sorted({"__".join(c["id"].split("__")[:2]) for c in stream["contexts"]})
            for model in keys:
                prefix = f"{seed}__{model}"
                target = data[f"{seed}__target_10"] / data[prefix + "__0.025__output_scale"]
                combined_target = np.concatenate((target, target), axis=0)
                results, spaces = {}, {}
                for name in ("legacy", "fixed", "aligned"):
                    design = np.concatenate([data[prefix + f"__{dt}__" + name] for dt in ("0.025", "0.0125")], axis=0)
                    record, prediction, basis = project(design, combined_target)
                    key = prefix + "__joint__" + name
                    rows.append({"seed": seed, "model": model, "view": "joint", "representation": name, **record})
                    saved[key + "__prediction"] = prediction
                    results[name], spaces[name] = record, basis
                legacy = np.concatenate([data[prefix + f"__{dt}__legacy"] for dt in ("0.025", "0.0125")], axis=0).reshape(-1, 26)
                normalized = legacy / np.asarray(results["legacy"]["feature_scale"])
                outside = normalized - spaces["aligned"] @ (spaces["aligned"].T @ normalized)
                nested.append({"seed": seed, "model": model,
                    "legacy_design_residual_in_numeric_aligned_span_linf": float(abs(outside).max()),
                    "legacy_design_residual_in_numeric_aligned_span_frobenius": float(np.linalg.norm(outside)),
                    "aligned_minus_legacy_mse": (np.asarray(results["aligned"]["mse_per_output"]) -
                                                np.asarray(results["legacy"]["mse_per_output"])).tolist()})
                for dt in ("0.025", "0.0125"):
                    old = data[prefix + f"__{dt}__legacy"]
                    native = np.concatenate((data[prefix + f"__{dt}__native_effective"], old[..., -2:]), axis=-1)
                    for name, design in (("legacy", old), ("native_unaggregated", native)):
                        record, prediction, _ = project(design, target)
                        key = prefix + f"__{dt}__" + name
                        rows.append({"seed": seed, "model": model, "view": dt, "representation": name, **record})
                        saved[key + "__prediction"] = prediction
                saved[prefix + "__target"] = target
    np.savez_compressed(args.output / "PROJECTIONS.npz", **saved)
    result = {"schema": "hepta.complete-state-TRAIN-observability-projections.v1", "rows": rows,
        "nested_span_checks": nested, "target_informed_svd_and_projection_count": len(rows),
        "new_numeric_subspace_projection_of_legacy_design_count": len(nested),
        "source_manifest_sha256": digest(args.source / "MANIFEST.json"), "script_sha256": digest(Path(__file__)),
        "supervised_computation": True, "future_arrays_read": False, "new_predictive_candidates": 0,
        "new_encoder_steps": 0, "inner_projection_seconds": sum(r["seconds"] for r in rows),
        "seconds": time.perf_counter() - began, "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    (args.output / "RESULTS.json").write_text(json.dumps(result, indent=2) + "\n")
    (args.output / "MANIFEST.json").write_text(json.dumps({p.name: digest(p) for p in args.output.iterdir() if p.is_file()}) + "\n")
    print(json.dumps({"count": len(rows), "seconds": result["seconds"], "rows": [
        {k: row[k] for k in ("seed", "model", "view", "representation", "shape", "rank", "nmse_per_family")}
        for row in rows], "nested": nested}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("source", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    run(parser.parse_args())
