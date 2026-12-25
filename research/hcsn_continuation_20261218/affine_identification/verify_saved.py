"""Audit retained inverse qualification arithmetic without rerunning its model."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def array(value, shape):
    result = np.asarray(value, dtype=np.float64)
    assert result.shape == shape and np.isfinite(result).all()
    return result


def close(first, second, tolerance=1e-12):
    assert np.allclose(first, second, rtol=tolerance, atol=tolerance)


def diagnostics(observation, parameters, saved, horizon, reset):
    x, sigma, refractory, kappa = parameters
    assert np.all(parameters > 0)
    assert 0 < saved["normalized_margin"] <= 12
    close(saved["normalized_margin"], x / (sigma * math.sqrt(horizon)))
    close(saved["reset_over_sigma"], reset / sigma)
    close(saved["remaining_duration"], horizon - refractory)
    residual = max(0.0, saved["remaining_duration"] - horizon / 2)
    assert residual == saved["two_event_roundoff_residual"]
    assert residual <= 256 * np.finfo(float).eps * horizon
    assert saved["remaining_duration"] > 0 and saved["reset_over_sigma"] > 0
    count, rate = saved["second_count"], saved["second_rate"]
    guard = 64 * np.finfo(float).eps
    assert guard * max(abs(observation[2]), abs(observation[2] - count)) < count < 1
    assert rate > guard * max(abs(observation[3]), abs(observation[3] - rate))
    close(observation[0], kappa * x * x)


def verify(root, result_path):
    protocol_path = root / "protocol_v1.json"
    protocol = json.loads(protocol_path.read_text())
    manifest_path = root / protocol["source_manifest"]
    manifest = json.loads(manifest_path.read_text())
    result = json.loads(result_path.read_text())
    assert protocol["status"] == "frozen"
    assert result["status"] == "complete" and result["passed"] is True
    assert result["frozen_identity_after"] is True
    assert result["protocol_sha256"] == sha256(protocol_path)
    assert result["manifest_sha256"] == sha256(manifest_path)
    source_checks = []
    for entry in manifest["files"]:
        path = root / entry["path"]
        assert path.stat().st_size == entry["bytes"]
        assert sha256(path) == entry["sha256"]
        source_checks.append({**entry, "current_bytes_match_frozen": True})
    static = json.loads((root / "STATIC_REVIEW_SNAPSHOT.json").read_text())
    for entry in static["source_files"]:
        assert sha256(root / entry["path"]) == entry["sha256"]

    records = result["records"]
    horizon, reset = protocol["horizon"], protocol["reset_margin"]
    recovery_spec = protocol["recovery_panel"]
    recovery_count = 2 ** 4 + recovery_spec["random_count"]
    derivative_spec = protocol["inverse_derivative_panel"]
    derivative_count = derivative_spec["random_count"]
    noise_spec = protocol["noise_panel"]
    names = [f"recovery_{i:03d}" for i in range(recovery_count)]
    names += [f"inverse_derivative_{i:02d}" for i in range(derivative_count)]
    names += [f"noise_{i}_{scale:g}" for i in range(len(noise_spec["points"]))
              for scale in noise_spec["absolute_standard_deviations"]]
    names += ["unresolved_tail_rejection", "two_channel_scale_ambiguity"]
    assert [row["name"] for row in records] == names
    assert all(row["passed"] is True for row in records)
    assert len(names) == 102

    recoveries, condition_numbers = [], []
    recovery_parameter_errors = []
    for row in records[:recovery_count]:
        parameters = array(row["parameters"], (4,))
        assert np.array_equal(parameters, row["case_inputs"]["parameters"])
        assert np.all(parameters >= recovery_spec["lower"])
        assert np.all(parameters <= recovery_spec["upper"])
        recovered = array(row["recovered"], (4,))
        observations = array(row["observations"], (4,))
        errors = np.abs(recovered - parameters)
        assert np.array_equal(errors, array(row["absolute_errors"], (4,)))
        assert errors.max() <= recovery_spec["parameter_absolute_tolerance"]
        formula, reference = row["formula_determinant"], row["reference_determinant"]
        assert formula > 0 and reference > 0
        ratio_error = abs(formula / reference - 1)
        assert ratio_error == row["determinant_relative_error"]
        assert ratio_error <= recovery_spec["determinant_relative_tolerance"]
        jacobian = array(row["jacobian"], (4, 4))
        rounded_matrix_det = float(np.linalg.det(jacobian))
        rounded_matrix_relative_error = abs(rounded_matrix_det / reference - 1)
        assert rounded_matrix_relative_error < 1e-10
        condition = float(np.linalg.cond(jacobian))
        close(condition, row["condition_number_2"])
        diagnostics(observations, recovered, row["diagnostics"], horizon, reset)
        condition_numbers.append(condition)
        recovery_parameter_errors.append(errors)
        recoveries.append({"name": row["name"], "maximum_parameter_error": float(errors.max()),
                           "determinant_ratio_error": ratio_error,
                           "rounded_reference_matrix_determinant_relative_error": rounded_matrix_relative_error,
                           "condition_number_2": condition})

    derivatives = []
    for row in records[recovery_count:recovery_count + derivative_count]:
        parameters = array(row["parameters"], (4,))
        assert np.array_equal(parameters, row["case_inputs"]["parameters"])
        assert np.all(parameters >= derivative_spec["lower"])
        assert np.all(parameters <= derivative_spec["upper"])
        observations = array(row["observations"], (4,))
        step = derivative_spec["observation_coordinate_step"]
        assert np.array_equal(array(row["plus_observations_by_column"], (4, 4)),
                              observations + step * np.eye(4))
        assert np.array_equal(array(row["minus_observations_by_column"], (4, 4)),
                              observations - step * np.eye(4))
        plus = array(row["plus_parameters_by_column"], (4, 4))
        minus = array(row["minus_parameters_by_column"], (4, 4))
        numeric = ((plus - minus) / (2 * step)).T
        assert np.array_equal(numeric, array(row["numeric_inverse_jacobian"], (4, 4)))
        reference = array(row["reference_inverse_jacobian"], (4, 4))
        forward = array(row["reference_forward_jacobian"], (4, 4))
        left = float(np.max(np.abs(forward @ reference - np.eye(4))))
        right = float(np.max(np.abs(reference @ forward - np.eye(4))))
        assert max(left, right) < 1e-11
        error = np.abs(numeric - reference)
        scaled = error / (derivative_spec["absolute_tolerance"]
                          + derivative_spec["relative_tolerance"] * np.abs(reference))
        assert float(error.max()) == row["maximum_absolute_error"]
        assert float(scaled.max()) == row["maximum_scaled_error"]
        assert np.all(scaled <= 1)
        derivatives.append({"name": row["name"], "raw_stencil_reconstruction_exact": True,
                            "maximum_absolute_error": float(error.max()),
                            "maximum_scaled_error": float(scaled.max()),
                            "forward_times_inverse_identity_error": left,
                            "inverse_times_forward_identity_error": right})

    noise_reviews = []
    noise_rows = records[recovery_count + derivative_count:-2]
    expected_noise = [(point, scale) for point in noise_spec["points"]
                      for scale in noise_spec["absolute_standard_deviations"]]
    for row, (point, scale) in zip(noise_rows, expected_noise):
        parameters = array(row["parameters"], (4,))
        assert np.array_equal(parameters, point)
        assert np.array_equal(parameters, row["case_inputs"]["parameters"])
        assert row["absolute_noise_std"] == scale == row["case_inputs"]["absolute_noise_std"]
        unperturbed = array(row["unperturbed_observations"], (4,))
        assert len(row["outcomes"]) == noise_spec["draws_each"]
        errors, perturbations, rejected = [], [], []
        for index, outcome in enumerate(row["outcomes"]):
            observation = array(outcome["observation"], (4,))
            perturbations.append(observation - unperturbed)
            if outcome["accepted"]:
                recovered = array(outcome["recovered"], (4,))
                error = np.abs(recovered - parameters)
                assert np.array_equal(error, array(outcome["absolute_errors"], (4,)))
                diagnostics(observation, recovered, outcome["diagnostics"], horizon, reset)
                errors.append(error)
            else:
                assert isinstance(outcome["rejection"], str) and outcome["rejection"]
                rejected.append({"index": index, "reason": outcome["rejection"]})
        errors = np.asarray(errors).reshape((-1, 4))
        perturbations = np.asarray(perturbations)
        noise_reviews.append({"name": row["name"], "draws_retained": len(row["outcomes"]),
                              "accepted": len(errors), "rejected": len(rejected),
                              "rejections": rejected, "absolute_noise_std": scale,
                              "noise_coordinate_order": ["C", "P", "M", "J"],
                              "parameter_coordinate_order": ["x", "sigma", "r", "kappa"],
                              "realized_noise_mean_by_coordinate": perturbations.mean(0).tolist(),
                              "realized_noise_rms_by_coordinate": np.sqrt(np.mean(perturbations ** 2, 0)).tolist(),
                              "maximum_parameter_absolute_errors": errors.max(0).tolist() if len(errors) else None,
                              "parameter_rmse": np.sqrt(np.mean(errors ** 2, 0)).tolist() if len(errors) else None,
                              "maximum_parameter_error": float(errors.max()) if len(errors) else None,
                              "scope": "Descriptive retention/metric check only; acceptance and error magnitude are not qualification gates."})
    assert sum(row["draws_retained"] for row in noise_reviews) == 400

    tail = records[-2]
    assert np.array_equal(array(tail["parameters"], (4,)), protocol["known_tail_rejection"])
    assert tail["case_inputs"]["parameters"] == protocol["known_tail_rejection"]
    array(tail["observations"], (4,))
    assert tail["rejection"] == "second count is infeasible or unresolved at FP64 precision"
    assert "unexpected_recovered" not in tail
    scale_row = records[-1]
    scale_spec = protocol["two_channel_scale_counterexample"]
    assert scale_row["case_inputs"] == scale_spec
    base = array(scale_row["parameters"], (4,))
    alpha = scale_spec["alpha"]
    assert np.array_equal(base, scale_spec["point"])
    assert np.array_equal(array(scale_row["scaled_parameters"], (4,)),
                          base * np.array([alpha, alpha, 1, 1 / alpha ** 2]))
    difference = (array(scale_row["scaled_observations"], (4,))
                  - array(scale_row["observations"], (4,)))
    assert np.array_equal(difference, array(scale_row["difference"], (4,)))
    assert np.max(np.abs(difference[:2])) <= 1e-14
    assert np.max(np.abs(difference[2:])) > 1e-3

    return {"schema": "hcsn.affine-identification.independent-raw-review.v1", "passed": True,
            "scope": "Saved arrays, arithmetic, frozen hashes and result receipts only; no forward model, inverse, brentq, mpmath, differentiation, trajectories or fitting executed.",
            "source_commit_reported_by_parent": "7b14b14b9a41f7a593adaaf0491336005008cfb3",
            "result_sha256": sha256(result_path), "result_bytes": result_path.stat().st_size,
            "protocol_sha256": sha256(protocol_path), "manifest_sha256": sha256(manifest_path),
            "review_script_sha256": sha256(Path(__file__)), "frozen_source_checks": source_checks,
            "run_versions_from_receipt": result["versions"],
            "run_elapsed_seconds_from_receipt_not_independently_timed": result["elapsed_seconds"],
            "records": len(records), "numerical_domain_control_records": recovery_count + derivative_count + 2,
            "descriptive_noise_records": len(noise_reviews), "retained_noise_draws": 400,
            "recovery": {"cases": len(recoveries), "scalar_parameters": 4 * len(recoveries),
                         "maximum_absolute_parameter_error": float(np.max(recovery_parameter_errors)),
                         "maximum_absolute_error_by_parameter": np.max(recovery_parameter_errors, axis=0).tolist(),
                         "maximum_determinant_ratio_error": max(r["determinant_ratio_error"] for r in recoveries),
                         "maximum_rounded_matrix_determinant_relative_error": max(r["rounded_reference_matrix_determinant_relative_error"] for r in recoveries),
                         "condition_number_2_range": [min(condition_numbers), max(condition_numbers)],
                         "cases_recomputed": recoveries},
            "inverse_jacobian": {"cases": len(derivatives), "scalar_entries": 16 * len(derivatives),
                                 "retained_inverse_stencil_endpoints": 8 * len(derivatives),
                                 "maximum_absolute_error": max(r["maximum_absolute_error"] for r in derivatives),
                                 "maximum_scaled_error": max(r["maximum_scaled_error"] for r in derivatives),
                                 "maximum_forward_times_inverse_identity_error": max(r["forward_times_inverse_identity_error"] for r in derivatives),
                                 "maximum_inverse_times_forward_identity_error": max(r["inverse_times_forward_identity_error"] for r in derivatives),
                                 "cases_recomputed": derivatives},
            "noise": noise_reviews,
            "tail_rejection": {"receipt_verified": True, "inverse_rerun": False,
                               "parameters": tail["parameters"], "observations": tail["observations"],
                               "rejection": tail["rejection"]},
            "two_channel_scale_counterexample": {"parameter_transformation_exact": True,
                                                  "saved_difference_recomputed_exactly": True,
                                                  "channel_difference": difference.tolist()},
            "limitations": ["High-precision forward values and Jacobians are retained frozen-run references, not reevaluated in this review.",
                            "A nonsingular determinant on this compact panel gives no uniform global conditioning guarantee.",
                            "All noise draws are retained diagnostic data, not 400 robustness success gates.",
                            "Raw-channel inversion requires known horizon/reset, zero drift, cold state and the two-event chart; it is not LayerNorm inversion or label-only BP replacement."]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--result", type=Path)
    arguments = parser.parse_args()
    task_root = arguments.root.resolve()
    report = verify(task_root, arguments.result or task_root / "results/run_v1/results.json")
    (task_root / "RAW_REVIEW.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"passed": report["passed"], "records": report["records"],
                      "recovery_max": report["recovery"]["maximum_absolute_parameter_error"],
                      "fd_max": report["inverse_jacobian"]["maximum_absolute_error"],
                      "fd_scaled_max": report["inverse_jacobian"]["maximum_scaled_error"],
                      "noise_draws": report["retained_noise_draws"]}, indent=2))
