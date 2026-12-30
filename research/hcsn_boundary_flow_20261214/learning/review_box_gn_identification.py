"""Independent trial/quality audit and convex bounds for the box-GN run."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from independent_box_qp_bounds import tangent_bounds
from independent_review import IndependentField
from replay_system_identification import panel_observations, metrics

HERE = Path(__file__).resolve().parent
SCALE = np.array([.5, .9, .00049])
OFFSET = np.array([0., .3, 0.])


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--bp-result", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    started = time.perf_counter()
    result, bp = [json.loads(path.read_text()) for path in (args.result, args.bp_result)]
    protocol_path = HERE / "system_identification_protocol_v1.json"
    spec_path = HERE / "box_gn_identification_protocol_v1.json"
    protocol, spec = [json.loads(path.read_text()) for path in (protocol_path, spec_path)]
    assert result["source_sha256"]["base_protocol"] == bp["source_sha256"]["protocol"] == sha(protocol_path)
    assert result["source_sha256"]["box_protocol"] == sha(spec_path)
    assert result["source_sha256"]["box_gn_script"] == sha(HERE / "train_box_gn_identification.py")
    assert result["source_sha256"]["box_qp"] == sha(HERE / "box_qp.py")
    assert result["teacher_observation_sha256"] == bp["teacher_observation_sha256"]
    field = IndependentField(HERE.parent / "reference/liquidity_field_table_v1.json", protocol["graph"], 4.)
    targets = {name: panel_observations(field, panel, np.asarray(protocol["teacher_theta"]), protocol)[0]
               for name, panel in protocol["panels"].items()}
    channel_scale = np.asarray(protocol["channel_scales"] * field.graph.shape[0])
    def evaluate(theta, name):
        observed, derivatives = panel_observations(field, protocol["panels"][name], np.asarray(theta), protocol)
        residual = ((observed - targets[name]) / channel_scale).ravel() / np.sqrt(observed.size)
        jacobian = (derivatives[..., :3] / channel_scale[:, None]).reshape(-1, 3) * SCALE / np.sqrt(observed.size)
        return residual, jacobian, metrics(observed, targets[name], protocol)
    metric_errors = []
    for stage, theta_name in (("baseline", "student_initial_theta"), ("final", "student_final_theta")):
        for name in protocol["panels"]:
            _, _, observed = evaluate(result[theta_name], name)
            for key, value in observed.items():
                error = float(np.max(np.abs(np.asarray(value) - result[stage][name][key])))
                assert error < 1e-10
                metric_errors.append({"stage": stage, "panel": name, "metric": key, "absolute_difference": error})
    initial_residual, initial_jacobian, _ = evaluate(result["student_initial_theta"], "train")
    forward_gradient = 2 * initial_jacobian.T @ initial_residual
    gradient_errors = []
    for index, row in enumerate(result["gradient_check"]["records"]):
        assert row["absolute_difference"] == abs(row["analytic_forward"] - row["central_difference"])
        assert row["absolute_difference"] <= row["budget"]
        if index < 3:
            error = abs(float(forward_gradient[index]) - row["analytic_forward"])
            assert error < 1e-10
            gradient_errors.append(error)
    lower, upper = np.asarray(spec["parameter_lower"]), np.asarray(spec["parameter_upper"])
    parameters = (np.asarray(protocol["student_initial_theta"]) - OFFSET) / SCALE
    trial_reviews, qp_attempts, evaluated, accepted = [], 0, 0, 0
    previous_damping, previous_radius = spec["initial_damping"], spec["initial_radius"]
    for record in result["history"]:
        residual, jacobian, _ = evaluate(OFFSET + SCALE * parameters, "train")
        gradient, normal = jacobian.T @ residual, jacobian.T @ jacobian
        diagonal = np.maximum(np.diag(normal), spec["normal_diagonal_floor"])
        assert record["damping_before"] == previous_damping and record["radius_before"] == previous_radius
        for trial in record["trials"]:
            qp_attempts += 1
            direction = np.asarray(trial["normalized_step"])
            assert np.all(parameters + direction >= lower - 1e-14)
            assert np.all(parameters + direction <= upper + 1e-14)
            assert np.max(np.abs(direction)) <= trial["radius"] + 1e-12
            assert trial["damping"] == previous_damping and trial["radius"] == previous_radius
            predicted = float(-2 * gradient @ direction - direction @ normal @ direction)
            assert abs(predicted - trial["predicted_mse_decrease"]) < 2e-14
            qp = trial["qp"]
            box_lower, box_upper = np.asarray(qp["step_lower"]), np.asarray(qp["step_upper"])
            feasible_direction = np.clip(direction, box_lower, box_upper)
            correction = float(np.max(np.abs(feasible_direction - direction)))
            assert correction <= spec["qp_feasibility_tolerance"]
            bound = tangent_bounds(normal + trial["damping"] * np.diag(diagonal), gradient,
                                   feasible_direction, box_lower, box_upper)
            assert bound["global_objective_gap_upper"]["display_only"] < 1e-10
            review = {"outer_iteration": record["outer_iteration"], "attempt": trial["attempt"],
                      "reconstructed_quadratic_exact_gap_upper": bound["global_objective_gap_upper"],
                      "rounding_projection_max_abs": correction,
                      "recorded_projected_kkt_max_abs": qp["projected_kkt_max_abs"]}
            assert qp["faces_enumerated"] == 27 and qp["projected_kkt_max_abs"] <= spec["qp_projected_kkt_tolerance"]
            ratio = None
            if trial["candidate_evaluated_with_derivatives"]:
                evaluated += 1
                candidate_residual, _, _ = evaluate(trial["theta"], "train")
                loss = float(candidate_residual @ candidate_residual)
                assert abs(loss - trial["train_mse"]) < 1e-12
                ratio = trial["actual_mse_decrease"] / trial["predicted_mse_decrease"]
                assert ratio == trial["actual_over_predicted"]
                assert trial["actual_mse_decrease"] == record["pre_update_train_mse"] - trial["train_mse"]
                assert bool(ratio >= spec["acceptance_ratio_min"]) == trial["accepted"]
                review["independent_candidate_mse_error"] = abs(loss - trial["train_mse"])
            else:
                assert trial["predicted_mse_decrease"] <= 0 and not trial["accepted"]
            next_damping, next_radius = previous_damping, previous_radius
            if ratio is None or ratio < spec["poor_ratio"]:
                next_radius = max(spec["minimum_radius"], previous_radius * spec["poor_radius_factor"])
                next_damping = min(spec["maximum_damping"], previous_damping * spec["poor_damping_factor"])
            elif ratio > spec["good_ratio"]:
                next_damping = max(spec["minimum_damping"], previous_damping * spec["good_damping_factor"])
                if np.max(np.abs(direction)) >= spec["trust_boundary_fraction"] * previous_radius:
                    next_radius = min(spec["maximum_radius"], previous_radius * spec["good_boundary_radius_factor"])
            assert next_damping == trial["damping_after"] and next_radius == trial["radius_after"]
            previous_damping, previous_radius = next_damping, next_radius
            trial_reviews.append(review)
            accepted += int(trial["accepted"])
        assert record["damping_after"] == previous_damping and record["radius_after"] == previous_radius
        if record["stationary_noop"]:
            assert not record["trials"] and not record["accepted_update"]
            assert record["projected_half_gradient_infinity"] <= spec["projected_half_gradient_noop_tolerance"]
        parameters = np.asarray(record["post_update_normalized_parameters"])
    assert qp_attempts == result["qp_attempts"] and evaluated == result["candidate_evaluations"]
    assert accepted == result["accepted_updates"]
    expected_calls = 2 + 8 + evaluated + 2
    assert result["total_numpy_objective_and_derivative_evaluations"] == expected_calls
    assert result["numpy_single_trajectory_evaluations"] == expected_calls * 12
    assert result["numpy_rhs_evaluations_with_derivatives"] == expected_calls * 12 * protocol["steps"] * 3
    assert result["numpy_strict_stage_state_checks"] == expected_calls * 12 * (protocol["steps"] * 4 + 1)
    assert result["outer_iterations_completed"] == len(result["history"]) == 16
    quality = {}
    for name, prefix in (("train", "training"), ("heldout", "heldout")):
        final, initial = result["final"][name], result["baseline"][name]
        quality[name + "_relative_quality"] = final["normalized_mse"] / initial["normalized_mse"] <= protocol["quality_gates"][prefix + "_mse_ratio_max"]
        quality[name + "_absolute_quality"] = final["normalized_rmse"] <= protocol["quality_gates"][prefix + "_normalized_rmse_max"]
        assert quality[name + "_relative_quality"] == result["checks"][name + "_relative_quality"]
        assert quality[name + "_absolute_quality"] == result["checks"][name + "_absolute_quality"]
    report = {"schema": "hcsn-box-gn-independent-review-v1", "audit_pass": True,
              "scientific_outcome": result["status"], "same_teacher_target_bytes": True,
              "metric_comparisons": metric_errors, "initial_gradient_max_error": max(gradient_errors),
              "all_qp_attempts_reviewed": qp_attempts, "all_candidates_reviewed": evaluated,
              "trial_reviews": trial_reviews, "quality_checks": quality,
              "source_sha256": {"result": sha(args.result), "bp_result": sha(args.bp_result),
                                 "protocol": sha(spec_path), "review_script": sha(__file__),
                                 "exact_bound_checker": sha(HERE / "independent_box_qp_bounds.py")},
              "review_only_wall_seconds": time.perf_counter() - started,
              "scope": "Independent reconstruction of nonlinear candidate values and quadratic models; exact rational convex tangent bounds apply to each locally reconstructed binary-rational quadratic, not to the original nonlinear loss. This is a replay, not a new optimizer or timing measurement."}
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
