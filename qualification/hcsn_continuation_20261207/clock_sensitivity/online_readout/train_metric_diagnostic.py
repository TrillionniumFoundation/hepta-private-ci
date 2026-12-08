"""Label-free exact TRAIN ridge/mesh geometry audit; no model refit or prediction gate."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from train_rank import PINS

RIDGE = 1e-4
MESH = 10.


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def geometry(x, difference, metric):
    n, width = x.shape
    lower = np.linalg.cholesky(metric)
    transformed = np.linalg.solve(lower, x.T).T
    mesh = np.linalg.solve(lower, difference.T).T
    singular = np.linalg.svd(transformed / np.sqrt(n), compute_uv=False)
    augmented = np.vstack((transformed / np.sqrt(n), np.sqrt(RIDGE) * np.eye(width),
                           np.sqrt(MESH / len(mesh)) * mesh))
    _, singular_augmented, right = np.linalg.svd(augmented, full_matrices=False)
    smoother = (transformed @ right.T) / singular_augmented
    return {"generalized_design_singular_values": singular.tolist(),
            "ridge_only_effective_df_per_output": float(np.sum(singular ** 2 / (singular ** 2 + RIDGE))),
            "actual_ridge_plus_mesh_effective_df_per_output": float(np.sum(smoother ** 2) / n),
            "ridge_plus_mesh_augmented_condition": float(singular_augmented[0] / singular_augmented[-1]),
            "metric_condition": float(np.linalg.cond(metric)),
            "minimum_metric_eigenvalue": float(np.linalg.eigvalsh(metric)[0]),
            "maximum_metric_eigenvalue": float(np.linalg.eigvalsh(metric)[-1])}


def run(args):
    began = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=False)
    for name, expected in PINS.items():
        if sha(args.training / name) != expected:
            raise ValueError("original_train_artifact_pin:" + name)
    source_path = args.source_root / "qualification/hcsn_continuation_20261207/clock_sensitivity/response_alignment/feature_contract.py"
    expected_source = "87e7e7984d8e73715b9377908d4c3b58b5143d4e319c755cd499e3fb7681930a"
    if sha(source_path) != expected_source:
        raise ValueError("original_augmented_objective_source")
    rows = []
    records = json.loads((args.training / "RESULTS.json").read_text())["records"]
    change = np.diag(np.geomspace(.5, 2., 26))
    with np.load(args.training / "heads.npz", allow_pickle=False) as heads, np.load(
            args.training / "learning_arrays.npz", allow_pickle=False) as arrays:
        for record in records:
            key = f"{record['seed']}__{record['arm']}"
            selected = "iteration0_axis0"
            for iteration in record["iterations"]:
                for trial in iteration["trials"]:
                    if trial["accepted"]:
                        selected = f"iteration{iteration['iteration']}_step{trial['step']}"
            for stage, tag in (("baseline", "iteration0_axis0"), ("selected", selected)):
                feature = arrays[key + "__" + tag + "__train_feature"]
                scale = heads[key + "__scale"]
                metric = heads[key + "__metric"]
                weights = heads[key + "__" + ("baseline_weights" if stage == "baseline" else "learned_weights")]
                normalized = feature / scale
                x = normalized.reshape(-1, 26)
                raw = feature.reshape(-1, 26)
                half = len(normalized) // 2
                difference = (normalized[:half] - normalized[half:]).reshape(-1, 26)
                covariance = x.T @ x / len(x)
                singular = np.linalg.svd(x / np.sqrt(len(x)), compute_uv=False)
                numerical_threshold = max(x.shape) * np.finfo(float).eps * singular[0]
                actual = geometry(x, difference, metric)
                identity = geometry(x, difference, np.eye(26))
                # This changes a prior. Its degrees of freedom are descriptive;
                # no coefficient is fitted and no new candidate is evaluated.
                response_prior = geometry(x, difference, covariance + RIDGE * np.eye(26))
                transported = geometry(x @ change, difference @ change, change.T @ metric @ change)
                changed_weight = np.linalg.solve(change, weights)
                prediction_difference = float(abs(x @ weights - (x @ change) @ changed_weight).max())
                original_penalty = float(np.sum(weights * (metric @ weights)))
                transported_penalty = float(np.sum(changed_weight * ((change.T @ metric @ change) @ changed_weight)))
                df_error = abs(actual["actual_ridge_plus_mesh_effective_df_per_output"] - transported["actual_ridge_plus_mesh_effective_df_per_output"])
                if prediction_difference > 1e-10 or abs(original_penalty - transported_penalty) > 1e-10 * max(1., abs(original_penalty)) or df_error > 1e-8:
                    raise ArithmeticError("covariant_unit_change_identity")
                rows.append({"model": key, "stage": stage, "train_array": key + "__" + tag + "__train_feature",
                             "shape": list(x.shape), "feature_sha256": hashlib.sha256(feature.tobytes()).hexdigest(),
                             "scale": scale.tolist(), "raw_mean": raw.mean(axis=0).tolist(),
                             "raw_standard_deviation": raw.std(axis=0).tolist(),
                             "raw_rms": np.sqrt(np.mean(raw ** 2, axis=0)).tolist(),
                             "normalized_mean": x.mean(axis=0).tolist(), "normalized_rms": np.sqrt(np.diag(covariance)).tolist(),
                             "actual_metric": metric.tolist(), "metric_sha256": hashlib.sha256(metric.tobytes()).hexdigest(),
                             "normalized_design_singular_values": singular.tolist(),
                             "raw_design_condition": float(np.linalg.cond(raw)),
                             "normalized_design_condition": float(singular[0] / singular[-1]),
                             "numerical_rank": int(np.count_nonzero(singular > numerical_threshold)),
                             "numerical_rank_threshold": float(numerical_threshold),
                             "actual_inherited_metric": actual, "hypothetical_identity_metric": identity,
                             "hypothetical_current_response_second_moment_metric": response_prior,
                             "coordinate_transport": {"prediction_maximum_error": prediction_difference,
                                 "original_penalty": original_penalty, "transported_penalty": transported_penalty,
                                 "effective_df_error": df_error,
                                 "untransported_penalty_after_units_change": float(np.sum(changed_weight * (metric @ changed_weight)))}})
    result = {"schema": "hepta.exposed-train-actual-metric-audit.v1", "rows": rows,
              "source_sha256": sha(__file__), "original_artifact_pins": PINS, "objective_source_sha256": expected_source,
              "ridge_augmented_row_amplitude": float(np.sqrt(RIDGE)), "ridge_normal_equation_coefficient": RIDGE,
              "mesh_normal_equation_coefficient": MESH, "design_rows_normalized_by_sqrt_sample_count": True,
              "no_intercept_in_response_profile": True, "metric_source": "28-feature centered original-activity covariance plus 1e-4 identity, inherited top-left 26x26 after response subtraction",
              "feature_second_moment_not_centered_covariance": True,
              "new_encoder_steps": 0, "new_fits": 0, "labels_accessed": False,
              "validation_or_future_arrays_accessed": False, "new_candidates": 0,
              "hypothetical_df_is_not_task_benefit": True, "old_unknown_recomputed": False,
              "old_clock_observed": 5, "old_clock_unknown": 1,
              "seconds": time.perf_counter() - began, "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    (args.output / "RESULTS.json").write_text(json.dumps(result, indent=2) + "\n")
    (args.output / "MANIFEST.json").write_text(json.dumps({"RESULTS.json": sha(args.output / "RESULTS.json")}) + "\n")
    print(json.dumps({"seconds": result["seconds"], "rows": [{"model": v["model"], "stage": v["stage"],
          "actual_df": v["actual_inherited_metric"]["actual_ridge_plus_mesh_effective_df_per_output"],
          "identity_df": v["hypothetical_identity_metric"]["actual_ridge_plus_mesh_effective_df_per_output"],
          "current_response_df": v["hypothetical_current_response_second_moment_metric"]["actual_ridge_plus_mesh_effective_df_per_output"],
          "actual_augmented_condition": v["actual_inherited_metric"]["ridge_plus_mesh_augmented_condition"]} for v in rows]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("training", "source-root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    run(parser.parse_args())
