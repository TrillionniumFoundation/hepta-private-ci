"""Extract saved artifacts only; do not import any scientific implementation."""

import csv
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def read(relative):
    return json.loads((ROOT / relative).read_text())


def identity(relative):
    raw = (ROOT / relative).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(relative, value):
    with (ROOT / relative).open("x") as handle:
        handle.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def main():
    result = read("outputs/RESULTS.json")
    measure = read("outputs/MEASURE.json")
    receipt = read("SUPERVISOR_RECEIPT.json")
    fixture = read("outputs/FROZEN_INPUTS.json")[0]
    assert receipt["launch_count"] == 1
    assert receipt["source_commit"] == "4614e257736b56da80b77172d43aeb6a2313fe2b"
    assert result["completed_case_count"] == 1
    case = result["cases"][0]
    solver = case["solver"]
    audit = case["audit"]
    checks = []
    for scope, values in ((case["name"], audit["checks"]),
                          ("fixed_guards", result["fixed_guard_checks"]["checks"])):
        for name, value in values.items():
            assert type(value) is bool
            checks.append({"scope": scope, "name": name, "passed": value})
    assert len(checks) == result["required_check_count"]
    assert sum(item["passed"] for item in checks) == result["passed_check_count"]
    failed = [item for item in checks if not item["passed"]]
    assert receipt["same_task_fixture_identity"]["passed"]
    snapshots = case["cost_snapshots"]
    phase_oracles = {
        "nonlinear_solver": snapshots["after_solver"]["total_oracle_calls"] - snapshots["before_solver"]["total_oracle_calls"],
        "fixed_readout_baseline": snapshots["after_baseline"]["total_oracle_calls"] - snapshots["after_solver"]["total_oracle_calls"],
        "independent_audit": snapshots["after_independent_audit"]["total_oracle_calls"] - snapshots["after_baseline"]["total_oracle_calls"],
    }
    phase_oracles["witness_and_guards"] = measure["complete_scientific_ledger"]["total_oracle_calls"] - sum(phase_oracles.values())
    points = audit["derivative_points"]
    fields = ["accepted_steps", "target_residual_l2", "protection_residual_l2", "physical_edit_norm", "objective"]
    history = [{key: row[key] for key in fields} for row in solver["history"]]
    iterations = []
    for row in solver["iterations"]:
        iterations.append({
            "outer_iteration": row["outer_iteration"],
            "damping": row["damping"],
            "cg_iterations": row["cg"]["iterations"],
            "cg_final_record": row["cg"]["history"][-1],
            "trials": [
                {
                    **{key: value for key, value in trial.items() if not isinstance(value, (dict, list))},
                    "normal_residual_history": [
                        {key: point[key] for key in ("iteration", "protection_residual_l2")}
                        for point in trial["normal_history"]
                    ],
                }
                for trial in row["line_search"]
            ],
        })
    summary = {
        "schema": "hepta.pft.multitarget-adaptive-postrun-review.v1",
        "analysis_scope": "Standard-library extraction of persisted artifacts only; no model, target, derivative, spectral evaluation, training, parameter changes or retry.",
        "source_commit": receipt["source_commit"],
        "source_artifacts": {name: identity(name) for name in (
            "outputs/RESULTS.json", "outputs/MEASURE.json", "outputs/FROZEN_INPUTS.json",
            "outputs/SOURCE_HASHES.json", "SUPERVISOR_RECEIPT.json")},
        "profile_launch_count": receipt["launch_count"],
        "return_code": receipt["return_code"],
        "external_deadline_exceeded": receipt["external_deadline_exceeded"],
        "exception": result["exception"],
        "required_checks": len(checks), "passed_checks": sum(item["passed"] for item in checks),
        "failed_checks": failed,
        "primary_success": result["representation_capacity_demonstrated"],
        "solver_status": solver["status"], "solver_reason": solver["reason"],
        "accepted_steps": solver["accepted_steps"],
        "independent_final_target_residual_l2": audit["independent_final_target_residual_l2"],
        "independent_final_protection_residual_l2": audit["independent_final_protection_residual_l2"],
        "independent_final_projected_gradient_l2": audit["independent_final_projected_gradient_l2"],
        "witness_edit_norm": fixture["witness_edit_norm"],
        "witness_protection_residual": fixture["witness_protection_residual"],
        "baseline": {key: value for key, value in case["baseline"].items() if key != "theta"},
        "independent_fixed_U_rank": audit["independent_fixed_U_rank"],
        "independent_fixed_U_singular_values": audit["independent_fixed_U_singular_values"],
        "independent_fixed_U_irreducible_residual_l2": audit["independent_fixed_U_irreducible_residual_l2"],
        "independent_baseline_target_residual_l2": audit["independent_baseline_target_residual_l2"],
        "independent_baseline_protection_residual_l2": audit["independent_baseline_protection_residual_l2"],
        "maximum_normal_replay_difference": audit["maximum_normal_replay_difference"],
        "maximum_normal_initial_remainder_excess": audit["maximum_normal_initial_remainder_excess"],
        "maximum_normal_map_reference_difference": audit["maximum_normal_map_reference_difference"],
        "whole_ball_bound_formula_maximum_difference": audit["whole_ball_bound_formula_maximum_difference"],
        "whole_ball_bound_formula_tolerance": audit["whole_ball_bound_formula_tolerance"],
        "readout_dual_lower_bound": audit["readout_dual_lower_bound"],
        "baseline_constrained_stationarity_residual": audit["baseline_constrained_stationarity_residual"],
        "baseline_minimum_norm_residual": audit["baseline_minimum_norm_residual"],
        "history": history,
        "same_task_fixture_identity": receipt["same_task_fixture_identity"],
        "damping_schedule": solver["damping_schedule"],
        "adaptive_damping_independent_checks": audit["adaptive_damping_independent_checks"],
        "accepted_step_independent_checks": audit["accepted_step_independent_checks"],
        "iterations": iterations,
        "derivative_summary": {
            "point_count": len(points),
            "maximum_jvp_absolute_error": max(row["jvp_max_absolute_error"] for row in points),
            "maximum_vjp_absolute_error": max(row["vjp_max_absolute_error"] for row in points),
            "maximum_adjoint_dot_error": max(row["adjoint_dot_absolute_error"] for row in points),
            "maximum_scalar_forward_error": max(row["scalar_forward_max_absolute_error"] for row in points),
            "dense_reference_cache_bytes": audit["dense_reference_cache_bytes"],
        },
        "whole_ball_bounds": solver["bounds"],
        "phase_oracle_calls": phase_oracles,
        "complete_scientific_ledger": measure["complete_scientific_ledger"],
        "execution": result["execution"],
        "internal_costs": {key: value for key, value in measure.items()
                           if key not in ("source_identity", "artifacts", "schema", "complete_scientific_ledger")},
        "external_costs": {key: receipt[key] for key in (
            "staging", "process_start_to_exit_wall_seconds", "child_user_cpu_seconds", "child_system_cpu_seconds",
            "postrun_artifact_hash_wall_seconds", "supervisor_wall_through_receipt_preparation_seconds", "scope")},
    }
    save("POSTRUN_SUMMARY.json", summary)
    save("NAMED_CHECKS.json", {"required_count": len(checks), "passed_count": sum(item["passed"] for item in checks),
                               "aggregate_is_not_an_additional_check": True, "checks": checks})
    with (ROOT / "TRAJECTORY.csv").open("x", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(history)
    print(json.dumps({"profile_launch_count": 1, "required_checks": len(checks), "passed_checks": sum(item["passed"] for item in checks),
                      "primary_success": result["representation_capacity_demonstrated"], "model_evaluations_in_this_script": 0}))


if __name__ == "__main__":
    main()
