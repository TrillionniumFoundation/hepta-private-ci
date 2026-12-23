"""Inspect sealed training features and run predeclared, non-adopting edit probes."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import numpy as np
from analytic_weight_edit import InfeasibleEdit, soft_preservation_exact_edit

PRIMES = (1_000_003, 1_000_033)
PINNED = {
    "fit_arrays.npz": "d24c9ab9151d612ab6936b6f6fdca0bd821c59d5d062ba9c7928f4c459a37fc5",
    "candidates.npz": "e74efef58e73601f8ca6f4b683f33230547539faccff448070cf45a9f371c9ed",
}


def modular_rank(matrix, prime):
    """Exact dyadic-rational rank lower bound and independent row certificate."""
    if prime < 3 or any(prime % divisor == 0 for divisor in range(2, int(prime**0.5) + 1)):
        raise ValueError("an odd prime is required")
    values = np.asarray(matrix, dtype=np.float64)
    if values.ndim != 2 or not np.isfinite(values).all():
        raise ValueError("a finite matrix is required")
    inverse_denominators = {}
    rows = []
    for row in values:
        reduced = []
        for value in row:
            numerator, denominator = float(value).as_integer_ratio()
            if denominator not in inverse_denominators:
                inverse_denominators[denominator] = pow(denominator, -1, prime)
            reduced.append((numerator % prime) * inverse_denominators[denominator] % prime)
        rows.append(reduced)
    a = np.array(rows, dtype=np.int64)
    row_ids = np.arange(a.shape[0])
    rank, pivots = 0, []
    for column in range(a.shape[1]):
        available = np.flatnonzero(a[rank:, column])
        if not len(available):
            continue
        pivot_row = rank + int(available[0])
        a[[rank, pivot_row]] = a[[pivot_row, rank]]
        row_ids[[rank, pivot_row]] = row_ids[[pivot_row, rank]]
        pivots.append(int(row_ids[rank]))
        a[rank] = (a[rank] * pow(int(a[rank, column]), -1, prime)) % prime
        if rank + 1 < len(a):
            factors = a[rank + 1:, column].copy()
            a[rank + 1:] = (a[rank + 1:] - factors[:, None] * a[rank]) % prime
        rank += 1
        if rank == min(a.shape):
            break
    return {"prime": prime, "rank_lower_bound": rank, "independent_row_indices": pivots}


def spectrum(matrix):
    singular = np.linalg.svd(matrix, compute_uv=False)
    relative = singular / singular[0]
    tolerances = {"dimension_scaled_fp64": float(max(matrix.shape) * np.finfo(np.float64).eps),
                  "dimension_scaled_fp32": float(max(matrix.shape) * np.finfo(np.float32).eps),
                  "reference_solver_rtol": 1e-10}
    return {"singular_values": singular.tolist(), "relative_singular_values": relative.tolist(),
            "condition_2": float(singular[0] / singular[-1]) if singular[-1] > 0 else None,
            "relative_rank_thresholds": tolerances,
            "effective_ranks": {name: int(np.count_nonzero(relative > tolerance))
                                for name, tolerance in tolerances.items()}}


def probe(design, stored_weight, key, ridge):
    w = stored_weight.astype(np.float64)[None, :]
    target = w @ key + .01
    try:
        if ridge == 0:
            _, singular, vt = np.linalg.svd(design, full_matrices=False)
            if np.any(singular <= 0):
                raise InfeasibleEdit("zero-ridge solve has a numerically zero singular value")
            projection = vt @ key
            coefficient = projection / singular[:, None]**2
            direction = vt.T @ coefficient
            delta = .01 * direction.T / float((projection.T @ coefficient).item())
        else:
            delta = soft_preservation_exact_edit(w, key, target, design.T, ridge=ridge).delta
        ideal_change = (design @ delta.T).ravel()
        candidate = (w.ravel() + delta.ravel()).astype(np.float32)
        stored_delta = candidate.astype(np.float64) - w.ravel()
        features32 = design[:, :-1].astype(np.float32)
        protected_change = (features32 @ candidate[:-1] + candidate[-1]
                            - (features32 @ stored_weight[:-1] + stored_weight[-1]))
        key32 = key[:-1].T.astype(np.float32)
        target_prediction = float((key32 @ candidate[:-1] + candidate[-1]).item())
        baseline_prediction = float((key32 @ stored_weight[:-1] + stored_weight[-1]).item())
        target_error = abs(target_prediction - float(target.item()))
        protected_rmse = float(np.sqrt(np.mean(protected_change.astype(np.float64)**2)))
        protected_max = float(np.max(abs(protected_change)))
        norm = float(np.linalg.norm(stored_delta))
        norm_budget = .1 * max(1., float(np.linalg.norm(w)))
        all_finite = all(np.isfinite(v) for v in (target_error, protected_rmse, protected_max, norm))
        return {"ridge": ridge, "status": "computed", "ideal_target_residual": float(abs(((w + delta) @ key - target).item())),
                "ideal_protected_rmse": float(np.sqrt(np.mean(ideal_change**2))),
                "ideal_protected_max": float(np.max(abs(ideal_change))),
                "fp32_target_error": target_error, "fp32_protected_rmse": protected_rmse,
                "fp32_protected_max": protected_max, "fp32_update_l2": norm,
                "fp32_actual_increment": target_prediction - baseline_prediction,
                "fp32_increment_error": abs(target_prediction - baseline_prediction - .01),
                "update_l2_budget": norm_budget,
                "local_budget_pass": bool(all_finite and target_error <= 1e-6
                                          and protected_rmse <= 1e-4 and protected_max <= 5e-4
                                          and norm <= norm_budget)}
    except (InfeasibleEdit, np.linalg.LinAlgError, FloatingPointError) as error:
        return {"ridge": ridge, "status": "rejected", "error": str(error), "local_budget_pass": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fit-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("matrix_gate_results.json"))
    args = parser.parse_args()
    began = time.perf_counter()
    seal = json.loads((args.fit_dir / "CANDIDATES_SEAL.json").read_text())
    for name, expected in PINNED.items():
        digest = hashlib.sha256((args.fit_dir / name).read_bytes()).hexdigest()
        if digest != expected or seal["sha256"][name] != digest:
            raise ValueError("frozen candidate data identity mismatch: " + name)
    rows = []
    with np.load(args.fit_dir / "fit_arrays.npz", allow_pickle=False) as fit, np.load(args.fit_dir / "candidates.npz", allow_pickle=False) as candidates:
        suffix = "__normalized_train_features32"
        names = sorted(name[:-len(suffix)] for name in fit.files if name.endswith(suffix))
        for name in names:
            features = fit[name + suffix]
            raw = fit[name + "__raw_train_features32"]
            weight = candidates[name + "__weights"]
            if features.shape != (128, 24) or features.dtype != np.float32 or weight.shape != (25,):
                raise ValueError("unexpected frozen feature or readout shape")
            design = np.column_stack((features, np.ones(len(features), dtype=np.float32))).astype(np.float64)
            raw_design = np.column_stack((raw, np.ones(len(raw), dtype=np.float32))).astype(np.float64)
            certificates = [modular_rank(design, prime) for prime in PRIMES]
            exact_rank_lower_bound = max(cert["rank_lower_bound"] for cert in certificates)
            full_rank = exact_rank_lower_bound == design.shape[1]
            normalized_spectrum = spectrum(design)
            row = {"candidate": name, "shape": list(design.shape),
                   "normalized_spectrum": normalized_spectrum, "raw_spectrum": spectrum(raw_design),
                   "modular_certificates": certificates, "exact_rank_lower_bound": exact_rank_lower_bound,
                   "full_column_rank_certified": full_rank,
                   "nonzero_edit_with_strict_exact_retention": "infeasible" if full_rank else "not_decided",
                   "strict_gate_is_about_stored_feature_values": True, "probes": []}
            _, _, feature_vt = np.linalg.svd(features.astype(np.float64), full_matrices=False)
            weak = feature_vt[-1].copy()
            weak *= 1. if weak[np.argmax(abs(weak))] >= 0 else -1.
            training_projection = features.astype(np.float64) @ weak
            projection_rms = float(np.sqrt(np.mean(training_projection**2)))
            row["weak_direction_training_projection_rms"] = projection_rms
            row["weak_direction_training_projection_max_abs"] = float(np.max(abs(training_projection)))
            row["weak_probe_to_training_projection_rms_ratio"] = 2 / projection_rms if projection_rms > 0 else None
            for probe_name, key in (("mean", np.r_[np.zeros(24), 1.]),
                                    ("weak_direction", np.r_[2 * weak, 1.])):
                row["probes"].append({"name": probe_name, "key": key.tolist(), "requested_change": .01,
                                      "trials": [probe(design, weight, key[:, None], ridge)
                                                 for ridge in (0., 1e-6, 1e-3, 1.)]})
            rows.append(row)
    report = {"consumed_files": PINNED, "candidate_count": len(rows),
              "protocol_sha256": hashlib.sha256(Path(__file__).with_name("MATRIX_GATE_PROTOCOL.md").read_bytes()).hexdigest(),
              "audit_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "edit_source_sha256": hashlib.sha256(Path(__file__).with_name("analytic_weight_edit.py").read_bytes()).hexdigest(),
              "numpy": np.__version__, "fresh_evaluation_read": False, "task_labels_read": False,
              "models_changed": False, "elapsed_seconds": time.perf_counter() - began,
              "strict_full_rank_infeasible_count": sum(row["full_column_rank_certified"] for row in rows),
              "rows": rows}
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    for arm in sorted({row["candidate"].split("_", 1)[1] for row in rows}):
        group = [row for row in rows if row["candidate"].endswith("_" + arm)]
        conditions = [row["normalized_spectrum"]["condition_2"] for row in group]
        print(json.dumps({"arm": arm, "count": len(group), "condition_range": [min(conditions), max(conditions)],
                          "fp32_ranks": [row["normalized_spectrum"]["effective_ranks"]["dimension_scaled_fp32"] for row in group],
                          "exact_full_rank_count": sum(row["full_column_rank_certified"] for row in group)}), flush=True)
    print(json.dumps({"output": str(args.output), "elapsed_seconds": report["elapsed_seconds"]}), flush=True)


if __name__ == "__main__":
    main()
