"""Fit eight unlabelled state bases without decoding any target or future array."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np

MANIFEST = "95588bed00dcd3b54ec8bb4a9832e85a068cc4e7a22c76bc3093023d51d1c37e"
TRAIN = "bca551c7120d597075e275279c1df00952f4f5d926d3ed46bce189fd53d9318a"
SEEDS = (930823, 930827)
MODELS = ("860201__hcsn", "860201__ordinary_linear", "860203__hcsn", "860203__ordinary_linear")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    with path.open("x") as target:
        json.dump(value, target, indent=2)
        target.write("\n")
        target.flush()
        os.fsync(target.fileno())


def learn_basis(state):
    began = time.perf_counter()
    if state.shape != (2, 64, 4, 226) or state.dtype != np.float64 or not np.isfinite(state).all():
        raise ValueError("fixed_unlabelled_TRAIN_state_shape")
    fast = state[..., :224].reshape(2, 64, 4, 8, 28)
    matrix = fast.reshape(4096, 28)
    started = time.perf_counter()
    _, singular, right = np.linalg.svd(matrix, full_matrices=False)
    svd_seconds = time.perf_counter() - started
    basis = right[:3].T.copy()
    for column in range(3):
        pivot = np.argmax(abs(basis[:, column]))
        if basis[pivot, column] < 0:
            basis[:, column] *= -1
    threshold = max(matrix.shape) * np.finfo(np.float64).eps * singular[0]
    orthogonality = float(abs(basis.T @ basis - np.eye(3)).max())
    if singular[2] <= threshold or orthogonality > 2e-12 or not np.isfinite(basis).all():
        raise ArithmeticError("fixed_three_direction_basis_numeric_gate")
    projected = matrix @ basis
    residual = matrix - projected @ basis.T
    feature = np.concatenate((projected.reshape(2, 64, 4, 24), state[..., -2:]), axis=-1)
    energy = float(np.sum(matrix ** 2))
    record = {"state_shape": list(state.shape), "svd_shape": list(matrix.shape),
              "singular_values": singular.tolist(), "rank_cutoff": float(threshold),
              "numerical_rank": int(np.count_nonzero(singular > threshold)),
              "fixed_k": 3, "fitted_projection_coefficients_stored": int(basis.size),
              "projection_shape": list(basis.shape), "predictive_feature_shape": list(feature.shape),
              "orthogonality_linf": orthogonality,
              "retained_state_energy_fraction": float(np.sum(singular[:3] ** 2) / energy),
              "reconstruction_relative_squared_error": float(np.sum(residual ** 2) / energy),
              "tail_energy_relative_squared_error": float(np.sum(singular[3:] ** 2) / energy),
              "third_fourth_relative_gap": float((singular[2] - singular[3]) / singular[0]),
              "unlabelled_rows": len(matrix), "rows_are_independent_samples": False,
              "state_projection_scalar_multiplies": int(len(matrix) * 28 * 3),
              "diagnostic_reconstruction_scalar_multiplies": int(len(matrix) * 3 * 28),
              "svd_seconds": svd_seconds, "seconds": time.perf_counter() - began}
    return basis, feature, record


def run(args):
    began = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=False)
    if digest(args.training / "MANIFEST.json") != MANIFEST or digest(args.training / "TRAIN.npz") != TRAIN:
        raise ValueError("frozen_TRAIN_source_identity")
    manifest = json.loads((args.training / "MANIFEST.json").read_text())
    if digest(args.training / "RESULTS.json") != manifest["RESULTS.json"]:
        raise ValueError("frozen_TRAIN_roster")
    source = json.loads((args.training / "RESULTS.json").read_text())
    if source["future_generated"] or tuple(r["seed"] for r in source["records"]) != SEEDS:
        raise ValueError("original_TRAIN_not_future")
    arrays, rows, decoded = {}, [], []
    with np.load(args.training / "TRAIN.npz", allow_pickle=False) as original:
        for seed in SEEDS:
            for model in MODELS:
                prefix = f"{seed}__{model}"
                names = [prefix + f"__{dt}__aligned" for dt in ("0.025", "0.0125")]
                decoded.extend(names)
                state = np.asarray([original[name] for name in names])
                basis, feature, record = learn_basis(state)
                arrays[prefix + "__basis"] = basis
                arrays[prefix + "__feature"] = feature
                arrays[prefix + "__singular"] = np.asarray(record["singular_values"])
                rows.append({"seed": seed, "model": model, **record})
    np.savez_compressed(args.output / "BASES.npz", **arrays)
    result = {"schema": "hepta.unlabelled-state-pca-bases.v1", "rows": rows,
              "decoded_source_arrays": decoded, "target_arrays_decoded": 0, "future_arrays_read": 0,
              "new_basis_fits": len(rows), "new_predictive_head_fits": 0, "new_model_steps": 0,
              "new_scientific_populations": 0, "stored_basis_coefficients": sum(r["fitted_projection_coefficients_stored"] for r in rows),
              "svd_seconds": sum(r["svd_seconds"] for r in rows), "seconds": time.perf_counter() - began,
              "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "pid": os.getpid(), "python": sys.version, "numpy": np.__version__,
              "source_commit": args.source_commit, "prior_unknown_cost": "UNKNOWN",
              "authority": "UNANCHORED", "hcsn_utility": "HOLD"}
    write(args.output / "RESULTS.json", result)
    write(args.output / "BASIS_SEAL.json", {
        "training_manifest_sha256": MANIFEST, "training_array_sha256": TRAIN,
        "bases_sha256": digest(args.output / "BASES.npz"), "fit_pid": os.getpid(),
        "target_arrays_decoded": 0, "future_exposed": False,
        "source_sha256": {name: digest(Path(__file__).with_name(name))
                          for name in ("basis.py", "PROTOCOL.md", "FUTURE_PROTOCOL.md", "PROOF.md")}})
    write(args.output / "MANIFEST.json", {p.name: digest(p) for p in sorted(args.output.iterdir()) if p.is_file()})
    print(json.dumps(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("training", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    run(parser.parse_args())
