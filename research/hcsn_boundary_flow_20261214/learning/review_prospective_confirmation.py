"""Read-only audit of every paired confirmation update and recorded cost.

The oracle uses the earlier direct tangent-stage implementation, not the new
shared A/B engine or either optimizer. Repeated parameter points are cached;
no optimization is performed and replay time is not training time.
"""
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
SCALE, OFFSET = np.array([.5, .9, .00049]), np.array([0., .3, 0.])


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require_close(left, right, tolerance=1e-10):
    left, right = np.asarray(left), np.asarray(right)
    if left.shape != right.shape or not np.isfinite(left).all() or not np.isfinite(right).all():
        raise AssertionError("finite equal-shape audit operands")
    error = float(np.max(np.abs(left - right)))
    if error > tolerance:
        raise AssertionError(f"audit numerical mismatch {error} > {tolerance}")
    return error


def gate(loss, baseline, spec):
    return loss <= spec["normalized_mse_max"] and loss <= baseline * spec["fraction_of_initial_mse_max"]


class Oracle:
    def __init__(self, protocol, table):
        self.protocol = protocol
        self.field = IndependentField(table, protocol["graph"], 4.)
        self.scale = np.asarray(protocol["channel_scales"] * len(protocol["graph"]))
        self.targets, self.cache, self.target_hashes = {}, {}, {}
        for case in protocol["cases"]:
            for name, panel in case["panels"].items():
                values, _ = panel_observations(self.field, panel, np.asarray(case["teacher_theta"]), protocol)
                self.targets[case["name"], name] = values
                self.target_hashes[case["name"], name] = hashlib.sha256(values.tobytes()).hexdigest()

    def evaluate(self, case, name, theta):
        theta = np.asarray(theta)
        key = (case["name"], name, theta.tobytes())
        if key not in self.cache:
            observed, tangent = panel_observations(self.field, case["panels"][name], theta, self.protocol)
            target = self.targets[case["name"], name]
            residual = ((observed - target) / self.scale).ravel() / np.sqrt(observed.size)
            jacobian = (tangent[..., :3] / self.scale[:, None]).reshape(-1, 3) * SCALE / np.sqrt(observed.size)
            self.cache[key] = {"residual": residual, "jacobian": jacobian,
                               "gradient": 2 * jacobian.T @ residual,
                               "mse": float(residual @ residual),
                               "metrics": metrics(observed, target, self.protocol)}
        return self.cache[key]


def adam_records(run, case, oracle, protocol):
    spec = protocol["adjoint_adam"]
    lower, upper = np.asarray(protocol["parameter_lower"]), np.asarray(protocol["parameter_upper"])
    parameters = (np.asarray(protocol["student_initial_theta"]) - OFFSET) / SCALE
    moment, variance = np.zeros(3), np.zeros(3)
    beta1, beta2 = spec["betas"]
    reviews = []
    for iteration, row in enumerate(run["history"], 1):
        assert row["iteration"] == iteration
        value = oracle.evaluate(case, "train", OFFSET + SCALE * parameters)
        loss_error = require_close(value["mse"], row["pre_update_train_mse"], 1e-12)
        gradient = np.asarray(row["adjoint_gradient"])
        gradient_error = require_close(value["gradient"], gradient, 1e-10)
        moment = beta1 * moment + (1 - beta1) * gradient
        variance = beta2 * variance + (1 - beta2) * gradient**2
        require_close(moment, row["first_moment"], 1e-15)
        require_close(variance, row["second_moment"], 1e-15)
        rate = spec["learning_rate"] if iteration <= 80 else spec["learning_rate_after_update80"]
        assert rate == row["learning_rate"]
        direction = -rate * (moment / (1 - beta1**iteration)) / (np.sqrt(variance / (1 - beta2**iteration)) + spec["epsilon"])
        candidate = np.clip(parameters + direction, lower, upper)
        step_error = require_close(candidate - parameters, row["normalized_step"], 1e-13)
        assert bool(np.any(candidate != parameters + direction)) == row["projection_active"]
        require_close(candidate, row["post_update_normalized_parameters"], 1e-13)
        require_close(OFFSET + SCALE * candidate, row["post_update_theta"], 1e-13)
        post = oracle.evaluate(case, "train", np.asarray(row["post_update_theta"]))
        post_error = require_close(post["mse"], row["post_update_train_mse"], 1e-12)
        reviews.append({"iteration": iteration, "independent_pre_loss_error": loss_error,
                        "independent_adjoint_gradient_error": gradient_error,
                        "moment_update_and_projected_step_error": step_error,
                        "independent_post_loss_error": post_error})
        parameters = np.asarray(row["post_update_normalized_parameters"])
    assert len(reviews) <= spec["maximum_updates"]
    return reviews, len(reviews), parameters


def box_records(run, case, oracle, protocol, spec):
    lower, upper = np.asarray(spec["parameter_lower"]), np.asarray(spec["parameter_upper"])
    parameters = (np.asarray(protocol["student_initial_theta"]) - OFFSET) / SCALE
    damping, radius = spec["initial_damping"], spec["initial_radius"]
    candidates, accepted, attempts, reviews = 0, 0, 0, []
    for iteration, row in enumerate(run["history"], 1):
        assert row["iteration"] == iteration
        value = oracle.evaluate(case, "train", OFFSET + SCALE * parameters)
        residual, jacobian = value["residual"], value["jacobian"]
        normal, half_gradient = jacobian.T @ jacobian, jacobian.T @ residual
        diagonal = np.maximum(np.diag(normal), spec["normal_diagonal_floor"])
        require_close(value["mse"], row["pre_update_train_mse"], 1e-12)
        projected = parameters - np.clip(parameters - half_gradient, lower, upper)
        projected_norm = float(np.max(np.abs(projected)))
        require_close(projected_norm, row["projected_half_gradient_infinity"], 1e-12)
        assert damping == row["damping_before"] and radius == row["radius_before"]
        assert len(row["trials"]) <= spec["maximum_attempts_per_iteration"]
        accepted_in_round, candidates_in_round = False, 0
        if row["stationary_noop"]:
            assert projected_norm <= spec["projected_half_gradient_noop_tolerance"] + 1e-14
            assert not row["trials"] and not row["accepted_update"]
        candidate = parameters.copy()
        for attempt, trial in enumerate(row["trials"], 1):
            assert not accepted_in_round
            assert trial["attempt"] == attempt
            assert trial["damping"] == damping and trial["radius"] == radius
            attempts += 1
            direction = np.asarray(trial["normalized_step"])
            step_lower = np.maximum(lower - parameters, -radius)
            step_upper = np.minimum(upper - parameters, radius)
            qp = trial["qp"]
            require_close(step_lower, qp["step_lower"], 1e-13)
            require_close(step_upper, qp["step_upper"], 1e-13)
            assert np.all(direction >= step_lower - 1e-12) and np.all(direction <= step_upper + 1e-12)
            candidate = parameters + direction
            assert np.all(candidate >= lower - 1e-13) and np.all(candidate <= upper + 1e-13)
            require_close(OFFSET + SCALE * candidate, trial["theta"], 1e-13)
            prediction = float(-2 * half_gradient @ direction - direction @ normal @ direction)
            predicted_error = require_close(prediction, trial["predicted_mse_decrease"], 1e-12)
            point = np.clip(direction, step_lower, step_upper)
            bound = tangent_bounds(normal + damping * np.diag(diagonal), half_gradient, point, step_lower, step_upper)
            gap = bound["global_objective_gap_upper"]
            assert gap["display_only"] < 1e-10
            assert qp["positive_definite_cholesky_passed"] and qp["faces_enumerated"] == 27
            assert qp["projected_kkt_max_abs"] <= spec["qp_projected_kkt_tolerance"]
            ratio, loss_error = None, None
            if trial["candidate_evaluated_with_derivatives"]:
                candidates += 1
                candidates_in_round += 1
                post = oracle.evaluate(case, "train", trial["theta"])
                loss_error = require_close(post["mse"], trial["train_mse"], 1e-12)
                assert trial["actual_mse_decrease"] == row["pre_update_train_mse"] - trial["train_mse"]
                ratio = trial["actual_mse_decrease"] / trial["predicted_mse_decrease"]
                assert ratio == trial["actual_over_predicted"]
                assert bool(ratio >= spec["acceptance_ratio_min"]) == trial["accepted"]
            else:
                assert trial["predicted_mse_decrease"] <= 0 and not trial["accepted"]
            old_radius = radius
            if ratio is None or ratio < spec["poor_ratio"]:
                radius = max(spec["minimum_radius"], radius * spec["poor_radius_factor"])
                damping = min(spec["maximum_damping"], damping * spec["poor_damping_factor"])
            elif ratio > spec["good_ratio"]:
                damping = max(spec["minimum_damping"], damping * spec["good_damping_factor"])
                if np.max(np.abs(direction)) >= spec["trust_boundary_fraction"] * old_radius:
                    radius = min(spec["maximum_radius"], old_radius * spec["good_boundary_radius_factor"])
            assert radius == trial["radius_after"] and damping == trial["damping_after"]
            reviews.append({"iteration": iteration, "attempt": attempt, "independent_candidate_loss_error": loss_error,
                            "independent_predicted_decrease_error": predicted_error,
                            "reconstructed_convex_quadratic_gap_upper": gap,
                            "accepted": trial["accepted"]})
            if trial["accepted"]:
                accepted_in_round = True
                accepted += 1
        assert candidates_in_round == row["candidate_evaluations_including_derivatives"]
        assert accepted_in_round == row["accepted_update"]
        assert row["retained_original_parameters"] == (not accepted_in_round)
        expected = candidate if accepted_in_round else parameters
        require_close(expected, row["post_update_normalized_parameters"], 1e-13)
        parameters = np.asarray(row["post_update_normalized_parameters"])
        post = oracle.evaluate(case, "train", OFFSET + SCALE * parameters)
        require_close(post["mse"], row["post_update_train_mse"], 1e-12)
        assert damping == row["damping_after"] and radius == row["radius_after"]
    assert len(run["history"]) <= spec["outer_iterations"]
    assert candidates == run["candidate_evaluations"] and attempts == run["qp_attempts"]
    assert accepted == run["accepted_updates"]
    assert candidates - accepted == run["rejected_evaluated_candidates"]
    return reviews, candidates, parameters


def review_run(run, case, oracle, protocol, spec):
    assert run["teacher_theta"] == case["teacher_theta"]
    assert run["student_initial_theta"] == protocol["student_initial_theta"]
    metric_errors, hash_rows = [], []
    for name in ("train", "heldout"):
        local_hash = oracle.target_hashes[case["name"], name]
        remote_hash = run["teacher_observation_sha256"][name]
        hash_rows.append({"panel": name, "independent_teacher_sha256": local_hash,
                          "recorded_teacher_sha256": remote_hash, "byte_identity": local_hash == remote_hash})
        for stage, theta_name in (("baseline", "student_initial_theta"), ("final", "student_final_theta")):
            value = oracle.evaluate(case, name, run[theta_name])
            for key in ("normalized_mse", "normalized_rmse", "physical_channel_rmse"):
                error = require_close(value["metrics"][key], run[stage][name][key], 1e-10)
                metric_errors.append({"stage": stage, "panel": name, "metric": key, "absolute_difference": error})
    baseline = oracle.evaluate(case, "train", run["student_initial_theta"])
    gradient_error = require_close(baseline["gradient"], run["initial_gradient_check"]["adjoint"], 1e-10)
    require_close(baseline["gradient"], run["initial_gradient_check"]["forward"], 1e-10)
    if run["method"] == "adjoint_adam":
        histories, candidates, parameters = adam_records(run, case, oracle, protocol)
    else:
        assert run["method"] == "box_gn"
        histories, candidates, parameters = box_records(run, case, oracle, protocol, spec)
    require_close(OFFSET + SCALE * parameters, run["student_final_theta"], 1e-13)
    checks = {"common_initial_gradient": True}
    for name, gates in (("train", protocol["common_train_gate"]), ("heldout", protocol["heldout_gate"])):
        initial, final = run["baseline"][name]["normalized_mse"], run["final"][name]["normalized_mse"]
        ratio = final / initial
        assert ratio == run["final"][name]["mse_fraction_of_initial"]
        checks[name + "_absolute"] = final <= gates["normalized_mse_max"]
        checks[name + "_relative"] = ratio <= gates["fraction_of_initial_mse_max"]
    assert checks == run["checks"] and all(checks.values()) == run["pass"]
    first = 0 if gate(run["baseline"]["train"]["normalized_mse"], run["baseline"]["train"]["normalized_mse"], protocol["common_train_gate"]) else None
    for row in run["history"]:
        passed = gate(row["post_update_train_mse"], run["baseline"]["train"]["normalized_mse"], protocol["common_train_gate"])
        assert passed == row["train_gate_pass"]
        assert first is None
        if passed:
            first = row["iteration"]
    if first is None:
        assert run["first_train_gate"] is None
    else:
        assert first == run["first_train_gate"]["iteration"]
        assert first == run["iterations_completed"]
    assert run["iterations_completed"] == len(run["history"])
    assert run["training_objective_evaluations"] == 1 + candidates
    panels, per_panel_rhs = 5 + candidates, 12 * protocol["steps"] * 3
    per_panel_check = 12 * (6 * protocol["steps"] + 1)
    expected = {"rhs_with_local_derivatives": panels * per_panel_rhs,
                "strict_stage_state_checks": panels * per_panel_check, "panel_evaluations": panels}
    assert run["total_counts"] == expected
    assert run["cumulative_counts_after_train_teacher"] == {"rhs_with_local_derivatives": per_panel_rhs,
        "strict_stage_state_checks": per_panel_check, "panel_evaluations": 1}
    assert run["cumulative_counts_after_training"] == {"rhs_with_local_derivatives": (2 + candidates) * per_panel_rhs,
        "strict_stage_state_checks": (2 + candidates) * per_panel_check, "panel_evaluations": 2 + candidates}
    timings = run["timings_seconds"]
    total = timings["fresh_start_to_heldout_validated_result"]
    components = sum(value for key, value in timings.items() if key != "fresh_start_to_heldout_validated_result")
    assert all(np.isfinite(value) and value >= 0 for value in timings.values()) and components <= total + 1e-8
    if first is not None:
        assert run["first_train_gate"]["seconds"] <= total - timings["heldout_teacher_initial_and_final_evaluation"] + 1e-8
    return {"case": run["case"], "replicate": run["replicate"], "method": run["method"],
            "teacher_hash_checks": hash_rows, "metric_errors": metric_errors, "initial_gradient_error": gradient_error,
            "update_or_candidate_reviews": histories, "all_cost_counts_agree": True,
            "first_train_gate_iteration": first, "scientific_quality_pass": run["pass"]}


def main():
    parser = argparse.ArgumentParser()
    for name in ("result", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    started = time.perf_counter()
    result = json.loads(args.result.read_text())
    protocol_path = HERE / "prospective_confirmation_protocol_v1.json"
    protocol = json.loads(protocol_path.read_text())
    manifest_path = HERE / "prospective_confirmation_manifest_v1.json"
    manifest = json.loads(manifest_path.read_text())
    spec = json.loads((HERE / "box_gn_identification_protocol_v1.json").read_text())
    assert result["source_sha256"]["protocol"] == sha(protocol_path)
    assert result["source_sha256"]["manifest"] == sha(manifest_path)
    for path, digest in manifest["files_sha256"].items():
        assert result["source_sha256"][path] == sha(HERE.parent / path) == digest
    oracle = Oracle(protocol, HERE.parent / "reference/liquidity_field_table_v1.json")
    cases = {case["name"]: case for case in protocol["cases"]}
    reviews = []
    expected_order = [(block["case"], block["replicate"], method)
                      for block in protocol["paired_orders"] for method in block["order"]]
    actual_order = [(run["case"], run["replicate"], run["method"]) for run in result["runs"]]
    assert actual_order == expected_order[:len(actual_order)]
    for run in result["runs"]:
        reviews.append(review_run(run, cases[run["case"]], oracle, protocol, spec))
        print(json.dumps({"reviewed": actual_order[len(reviews) - 1], "unique_parameter_panel_replays": len(oracle.cache)}), flush=True)
    pair_checks = []
    for recorded in result["summary"]["pairs"]:
        members = {run["method"]: run for run in result["runs"]
                   if run["case"] == recorded["case"] and run["replicate"] == recorded["replicate"]}
        if len(members) < 2:
            assert not recorded["qualified_common_quality"] and not recorded["complete"]
            continue
        adam_run, box_run = members["adjoint_adam"], members["box_gn"]
        same_target = adam_run["teacher_observation_sha256"] == box_run["teacher_observation_sha256"]
        same_baseline = adam_run["baseline"] == box_run["baseline"]
        assert same_target == recorded["identical_target_hashes"] and same_baseline == recorded["identical_baselines"]
        qualified = adam_run["pass"] and box_run["pass"] and same_target and same_baseline
        assert qualified == recorded["qualified_common_quality"]
        row = {"case": recorded["case"], "replicate": recorded["replicate"], "qualified": qualified}
        if qualified:
            ratio = adam_run["timings_seconds"]["fresh_start_to_heldout_validated_result"] / box_run["timings_seconds"]["fresh_start_to_heldout_validated_result"]
            assert ratio == recorded["adam_over_box_end_to_end_ratio"]
            assert adam_run["first_train_gate"]["seconds"] / box_run["first_train_gate"]["seconds"] == recorded["adam_over_box_first_train_gate_ratio"]
            row["verified_end_to_end_ratio"] = ratio
        else:
            assert "adam_over_box_end_to_end_ratio" not in recorded
        pair_checks.append(row)
    assert len(reviews) == len(result["runs"])
    for summary in result["summary"]["cases"]:
        ratios = [row["verified_end_to_end_ratio"] for row in pair_checks if row["case"] == summary["case"] and row["qualified"]]
        assert summary["learning_tasks"] == 1 and summary["planned_timing_pairs"] == 3
        assert summary["qualified_timing_pairs"] == len(ratios)
        if ratios:
            assert summary["median_paired_end_to_end_ratio"] == float(np.median(ratios))
            assert summary["range_paired_end_to_end_ratio"] == [min(ratios), max(ratios)]
        else:
            assert "median_paired_end_to_end_ratio" not in summary
    checks = {"historical_gradient_preflight": result["historical_preflight"]["pass"],
              "qp_check": result["qp_check"]["pass"], "all_planned_runs_completed": len(reviews) == 12,
              "all_runs_common_train_and_heldout_quality": bool(reviews) and all(row["scientific_quality_pass"] for row in reviews),
              "all_pairs_identical_targets_and_baselines": all(row.get("identical_target_hashes", False)
                                                                and row.get("identical_baselines", False) for row in result["summary"]["pairs"])}
    assert checks == result["checks"] and all(checks.values()) == result["pass"]
    assert all(value == "1" for value in result["runtime"]["thread_environment"].values())
    sum_measured_windows = sum(run["timings_seconds"]["fresh_start_to_heldout_validated_result"] for run in result["runs"])
    assert sum_measured_windows + sum(result["shared_costs_seconds"].values()) <= result["payload_entry_to_completed_result_seconds"] + 1e-7
    all_hashes_match = all(row["byte_identity"] for review in reviews for row in review["teacher_hash_checks"])
    audit = {"schema": "hcsn-prospective-confirmation-independent-review-v1", "audit_pass": True,
             "recorded_scientific_outcome": result["status"], "independent_teacher_byte_identity": all_hashes_match,
             "source_sha256": {"result": sha(args.result), "protocol": sha(protocol_path), "review_script": sha(__file__),
                                "independent_tangent_source": sha(HERE / "replay_system_identification.py"),
                                "independent_qp_lower_bounds": sha(HERE / "independent_box_qp_bounds.py")},
             "review_runtime_numpy": np.__version__, "recorded_runtime_numpy": result["runtime"]["numpy"],
             "runs_reviewed": len(reviews), "learning_tasks": len(cases), "planned_timing_pairs_per_task": 3,
             "unique_parameter_panel_replays": len(oracle.cache), "run_reviews": reviews, "pair_checks": pair_checks,
             "replay_only_wall_seconds": time.perf_counter() - started,
             "training_reexecuted": False,
             "scope": "Earlier direct tangent-stage oracle reconstructs every recorded Adam gradient/update and box-GN candidate/acceptance, plus baseline/final metrics. Time ratios only recalculated from official paired windows; this replay adds no training timing claim. Teacher byte mismatch, if any, is reported explicitly across NumPy builds and does not silently become a hash pass."}
    with args.output.open("x") as stream:
        stream.write(json.dumps(audit, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: audit[key] for key in ("audit_pass", "recorded_scientific_outcome", "independent_teacher_byte_identity", "runs_reviewed", "unique_parameter_panel_replays", "pair_checks", "replay_only_wall_seconds")}))


if __name__ == "__main__":
    main()
