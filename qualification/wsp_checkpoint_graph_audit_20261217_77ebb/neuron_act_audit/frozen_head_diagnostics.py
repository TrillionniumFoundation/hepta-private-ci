"""Diagnose whether frozen affine-head edits can meet edit and retention rows.

This computes a numerical candidate in float64; it does not load, mutate, or
publish a model. Features must be the actual source model's augmented features,
including its bias coordinate when applicable. Outputs are pre-decoder deltas.
Original dtype/accumulation/decoder replay remains a separate required step.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np


def _array(value, name):
    value = np.asarray(value, dtype=np.float64)
    if value.ndim != 2 or not np.all(np.isfinite(value)):
        raise ValueError(f"{name} must be a finite two-dimensional array")
    return value


def _rank_svd(matrix, relative_tolerance, need_nullspace=False):
    # Never allocate a square row-count-sized U for a tall activation dump.
    full = need_nullspace and matrix.shape[0] < matrix.shape[1]
    u, singular, vh = np.linalg.svd(matrix, full_matrices=full)
    threshold = relative_tolerance * (float(singular[0]) if singular.size else 0.0)
    rank = int(np.count_nonzero(singular > threshold))
    return u, singular, vh, rank, threshold


def diagnose(edit_features, desired_output_delta, retain_features,
             relative_tolerance=None, residual_tolerance=1e-10):
    a = _array(edit_features, "edit_features")
    target = _array(desired_output_delta, "desired_output_delta")
    retain = _array(retain_features, "retain_features")
    if a.shape[0] == 0 or a.shape[1] == 0 or target.shape[1] == 0:
        raise ValueError("nonempty edit rows, feature width and outputs required")
    if target.shape[0] != a.shape[0] or retain.shape[1] != a.shape[1]:
        raise ValueError("incompatible edit, target, or retention geometry")
    if relative_tolerance is None:
        relative_tolerance = max(*a.shape, *retain.shape, 1) * np.finfo(float).eps
    if not np.isfinite(relative_tolerance) or relative_tolerance <= 0:
        raise ValueError("relative_tolerance must be positive and finite")
    if not np.isfinite(residual_tolerance) or residual_tolerance < 0:
        raise ValueError("residual_tolerance must be nonnegative and finite")
    _, sr, vr, retained_rank, retained_threshold = _rank_svd(retain, relative_tolerance, True)
    nullspace = vr[retained_rank:].T
    reduced = a @ nullspace
    u, singular, vh, reachable_rank, reduced_threshold = _rank_svd(reduced, relative_tolerance)
    if reachable_rank:
        coordinates = vh[:reachable_rank].T @ ((u[:, :reachable_rank].T @ target) / singular[:reachable_rank, None])
    else:
        coordinates = np.zeros((nullspace.shape[1], target.shape[1]))
    delta_transpose = nullspace @ coordinates
    edit_residual = a @ delta_transpose - target
    retain_residual = retain @ delta_transpose
    if not all(np.all(np.isfinite(x)) for x in (delta_transpose, edit_residual, retain_residual)):
        raise ValueError("nonfinite numerical candidate or residual; rescale and re-evaluate")
    edit_error = float(np.max(np.abs(edit_residual)))
    retain_error = float(np.max(np.abs(retain_residual))) if retain_residual.size else 0.0
    threshold = residual_tolerance * (1 + float(np.max(np.abs(target))))
    feasible = edit_error <= threshold and retain_error <= threshold
    return {
        "schema": "hepta.frozen-affine-feasibility-diagnostic.v1",
        "arithmetic": "numpy float64 SVD; numerical diagnosis, not exact proof",
        "source_model_evaluated": False,
        "parameters_mutated": False,
        "edit_rows": int(a.shape[0]),
        "retention_rows": int(retain.shape[0]),
        "feature_width_including_bias": int(a.shape[1]),
        "outputs": int(target.shape[1]),
        "retention_rank": retained_rank,
        "retention_nullity": int(nullspace.shape[1]),
        "reachable_edit_rank": reachable_rank,
        "retention_rank_threshold": retained_threshold,
        "edit_rank_threshold": reduced_threshold,
        "relative_svd_tolerance": relative_tolerance,
        "maximum_edit_residual": edit_error,
        "maximum_retention_residual": retain_error,
        "maximum_allowed_residual": threshold,
        "l2_candidate_norm": math.hypot(*delta_transpose.ravel()),
        "numerically_feasible": bool(feasible),
        "retention_singular_values": sr.tolist(),
        "reachable_singular_values": singular.tolist(),
        "candidate_delta_output_major": delta_transpose.T.tolist(),
        "unreachable_output_delta": (-edit_residual).tolist(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_npz", type=Path)
    parser.add_argument("output_json", type=Path)
    args = parser.parse_args()
    raw = args.input_npz.read_bytes()
    with np.load(args.input_npz, allow_pickle=False) as data:
        result = diagnose(data["edit_features"], data["desired_output_delta"], data["retain_features"])
    result["input_sha256"] = hashlib.sha256(raw).hexdigest()
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    with args.output_json.open("x") as out:
        json.dump(result, out, indent=2, allow_nan=False)
        out.write("\n")


if __name__ == "__main__":
    main()
