"""Audit every retained LM trial and both quality outcomes without retraining.

Finite differences additionally check full residual Jacobians at the initial
and final iterates. The scientific outcome remains quality_fail if the frozen
gate fails; a successful audit does not convert that outcome into a pass.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import time

import numpy as np
from independent_review import IndependentField
from replay_system_identification import panel_observations, metrics

HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def raw_from_theta(theta):
    w, eta, amp = theta
    return np.array([math.atanh(w / .5), math.log((eta - .3) / (1.2 - eta)),
                     math.log(amp / (.00049 - amp))])


def theta_and_chain(raw):
    sigma = 1 / (1 + np.exp(-raw[1:]))
    theta = np.array([.5 * np.tanh(raw[0]), .3 + .9 * sigma[0], .00049 * sigma[1]])
    chain = np.array([.5 * (1 - np.tanh(raw[0])**2),
                      .9 * sigma[0] * (1 - sigma[0]), .00049 * sigma[1] * (1 - sigma[1])])
    return theta, chain


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lm-result", type=Path, required=True)
    parser.add_argument("--bp-result", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    started = time.perf_counter()
    lm, bp = [json.loads(path.read_text()) for path in (args.lm_result, args.bp_result)]
    protocol_path = HERE / "system_identification_protocol_v1.json"
    lm_protocol_path = HERE / "lm_identification_protocol_v2.json"
    protocol = json.loads(protocol_path.read_text())
    specification = json.loads(lm_protocol_path.read_text())
    assert lm["source_sha256"]["base_protocol"] == bp["source_sha256"]["protocol"] == sha(protocol_path)
    assert lm["source_sha256"]["lm_protocol"] == sha(lm_protocol_path)
    assert lm["source_sha256"]["lm_script"] == sha(HERE / "train_lm_identification.py")
    assert lm["teacher_observation_sha256"] == bp["teacher_observation_sha256"]
    table = HERE.parent / "reference/liquidity_field_table_v1.json"
    field = IndependentField(table, protocol["graph"], 4.)
    targets = {name: panel_observations(field, panel, np.asarray(protocol["teacher_theta"]), protocol)[0]
               for name, panel in protocol["panels"].items()}
    scales = np.asarray(protocol["channel_scales"] * field.graph.shape[0])
    def evaluate(raw, panel_name):
        theta, chain = theta_and_chain(raw)
        observed, sensitivity = panel_observations(field, protocol["panels"][panel_name], theta, protocol)
        target = targets[panel_name]
        residual = ((observed - target) / scales).ravel() / np.sqrt(observed.size)
        jacobian = (sensitivity[..., :3] / scales[:, None]).reshape(-1, 3) * chain / np.sqrt(observed.size)
        return residual, jacobian, metrics(observed, target, protocol)
    metric_errors = []
    gradient_jacobians = []
    for stage, theta_key in (("baseline", "student_initial_theta"), ("final", "student_final_theta")):
        raw = raw_from_theta(lm[theta_key])
        for name in protocol["panels"]:
            residual, jacobian, observed_metrics = evaluate(raw, name)
            for key, value in observed_metrics.items():
                error = float(np.max(np.abs(np.asarray(value) - lm[stage][name][key])))
                assert error < 1e-10
                metric_errors.append({"stage": stage, "panel": name, "metric": key, "absolute_difference": error})
            if name == "train":
                finite = np.empty_like(jacobian)
                for coordinate in range(3):
                    step = 1e-5
                    delta = np.eye(3)[coordinate] * step
                    finite[:, coordinate] = (evaluate(raw + delta, name)[0] - evaluate(raw - delta, name)[0]) / (2 * step)
                error = float(np.max(np.abs(jacobian - finite)))
                assert error < 1e-8
                gradient_jacobians.append({"stage": stage, "full_residual_entries": int(jacobian.size),
                                           "central_difference_step": 1e-5,
                                           "maximum_jacobian_entry_error": error})
    trials_checked, acceptance_model = 0, []
    previous_theta = lm["student_initial_theta"]
    previous_damping = specification["initial_damping"]
    for record in lm["history"]:
        raw = raw_from_theta(previous_theta)
        residual, jacobian, _ = evaluate(raw, "train")
        normal, gradient = jacobian.T @ jacobian, jacobian.T @ residual
        diagonal = np.maximum(np.diag(normal), specification["normal_diagonal_floor"])
        loss = float(residual @ residual)
        assert abs(loss - record["pre_update_train_mse"]) < 1e-12
        assert abs(record["damping_before"] - previous_damping) < 1e-20
        assert abs(float(np.max(np.abs(gradient))) - record["half_gradient_infinity"]) < 1e-12
        for trial in record["trials"]:
            direction = np.linalg.solve(normal + trial["damping"] * np.diag(diagonal), -gradient)
            if np.linalg.norm(direction) > specification["raw_direction_l2_cap"]:
                direction *= specification["raw_direction_l2_cap"] / np.linalg.norm(direction)
            step = trial["line_scale"] * direction
            expected_theta = theta_and_chain(raw + step)[0]
            assert np.max(np.abs(expected_theta - trial["theta"])) < 1e-8
            candidate_residual, _, _ = evaluate(raw_from_theta(trial["theta"]), "train")
            candidate_loss = float(candidate_residual @ candidate_residual)
            assert abs(candidate_loss - trial["train_mse"]) < 1e-12
            threshold = loss - specification["armijo_coefficient"] * (-2 * gradient @ step)
            assert abs(threshold - trial["acceptance_threshold"]) < 1e-12
            assert bool(candidate_loss <= threshold) == trial["accepted"]
            trials_checked += 1
            if trial["accepted"]:
                predicted = loss - float(np.sum((residual + jacobian @ step)**2))
                acceptance_model.append({"outer_iteration": record["outer_iteration"],
                                         "actual_loss_decrease": loss - candidate_loss,
                                         "local_linear_residual_model_decrease": predicted,
                                         "actual_over_model_decrease": (loss - candidate_loss) / predicted,
                                         "raw_direction_length": float(np.linalg.norm(direction)),
                                         "accepted_line_scale": trial["line_scale"]})
        assert record["candidate_evaluations_including_derivatives"] == len(record["trials"])
        previous_theta, previous_damping = record["post_update_theta"], record["damping_after"]
    assert trials_checked == lm["candidate_evaluations"] == 30
    assert lm["accepted_updates"] == sum(row["accepted_update"] for row in lm["history"])
    assert lm["rejected_candidates"] == sum(not trial["accepted"] for row in lm["history"] for trial in row["trials"])
    expected_evaluations = 2 + 8 + trials_checked + 2
    assert lm["total_numpy_objective_and_derivative_evaluations"] == expected_evaluations == 42
    expected_trajectories = expected_evaluations * len(protocol["panels"]["train"]["physical_initial_state"])
    assert lm["numpy_single_trajectory_evaluations"] == expected_trajectories
    assert lm["numpy_rhs_evaluations_with_derivatives"] == expected_trajectories * protocol["steps"] * 3
    assert lm["numpy_strict_stage_state_checks"] == expected_trajectories * (protocol["steps"] * 4 + 1)
    assert lm["outer_iterations_completed"] == len(lm["history"]) == 16
    quality = {}
    for name, prefix in (("train", "training"), ("heldout", "heldout")):
        final, initial = lm["final"][name], lm["baseline"][name]
        ratio = final["normalized_mse"] / initial["normalized_mse"]
        quality[name + "_relative_quality"] = ratio <= protocol["quality_gates"][prefix + "_mse_ratio_max"]
        quality[name + "_absolute_quality"] = final["normalized_rmse"] <= protocol["quality_gates"][prefix + "_normalized_rmse_max"]
        assert quality[name + "_relative_quality"] == lm["checks"][name + "_relative_quality"]
        assert quality[name + "_absolute_quality"] == lm["checks"][name + "_absolute_quality"]
    assert not any(quality.values()) and lm["status"] == "quality_fail" and not lm["pass"]
    report = {"schema": "hcsn-lm-independent-review-v1", "audit_pass": True,
              "scientific_outcome": lm["status"], "common_teacher_bytes_match": True,
              "all_trial_values_and_decisions_reproduced": trials_checked,
              "full_residual_jacobian_checks": gradient_jacobians,
              "metric_comparisons": metric_errors, "quality_checks": quality,
              "accepted_trial_model_diagnostics_post_hoc": acceptance_model,
              "bp_payload_wall_seconds": bp["timings_seconds"]["payload_entry_to_completed_result"],
              "lm_payload_wall_seconds": lm["timings_seconds"]["payload_entry_to_completed_result"],
              "common_quality_speedup_claim": False,
              "source_sha256": {"bp_result": sha(args.bp_result), "lm_result": sha(args.lm_result),
                                 "base_protocol": sha(protocol_path), "lm_protocol": sha(lm_protocol_path),
                                 "review_script": sha(__file__)},
              "review_only_wall_seconds": time.perf_counter() - started,
              "scope": "Independent receipt/source/value checks and central differences on full residual Jacobians. No optimizer rerun and no altered acceptance gate. Recorded optimizer wall times remain historical for this replay."}
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
