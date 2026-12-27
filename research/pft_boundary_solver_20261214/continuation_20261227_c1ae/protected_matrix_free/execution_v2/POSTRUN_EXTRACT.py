"""Read persisted v2 results with the standard library; perform no model work."""

import hashlib
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def read_json(relative):
    return json.loads((ROOT / relative).read_text())


def source_identity(relative):
    raw = (ROOT / relative).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write_new(relative, value):
    raw = json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"
    with (ROOT / relative).open("x") as handle:
        handle.write(raw)


def stage_difference(before, after):
    counts = {
        key: after["counts"].get(key, 0) - before["counts"].get(key, 0)
        for key in sorted(set(before["counts"]) | set(after["counts"]))
    }
    return {
        "oracle_calls": after["total_oracle_calls"] - before["total_oracle_calls"],
        "count_changes": {key: value for key, value in counts.items() if value},
    }


def main():
    results = read_json("outputs/RESULTS.json")
    measure = read_json("outputs/MEASURE.json")
    receipt = read_json("SUPERVISOR_RECEIPT.json")
    fixtures = read_json("outputs/FROZEN_INPUTS.json")
    prior = read_json("../execution_v1/SUPERVISOR_RECEIPT.json")
    assert receipt["launch_count"] == 1 and prior["launch_count"] == 1
    assert receipt["return_code"] == 0 and prior["return_code"] == 1
    assert receipt["source_commit"] == "9ee3c96ff5904a0eb5193ba62563c4c5b58f9445"
    assert results["source_identity"]["source_commit"] == receipt["source_commit"]

    checks = []
    cases = []
    for result, fixture in zip(results["cases"], fixtures):
        assert result["name"] == fixture["name"]
        solver = result["solver"]
        audit = result["audit"]
        for name, passed in audit["checks"].items():
            assert type(passed) is bool
            checks.append({"scope": result["name"], "name": name, "passed": passed})
        edits = [x - x0 for x, x0 in zip(solver["theta"], fixture["theta0"])]
        steps = []
        for iteration in solver["iterations"]:
            trials = []
            for trial in iteration["line_search"]:
                scalars = {key: value for key, value in trial.items()
                           if not isinstance(value, (list, dict))}
                scalars["normal_residual_history"] = [
                    {key: item[key] for key in ("iteration", "protection_residual_l2")}
                    for item in trial.get("normal_history", [])
                ]
                trials.append(scalars)
            steps.append({
                "outer_iteration": iteration["outer_iteration"],
                "cg_iterations": iteration["cg"]["iterations"],
                "cg_final_record": iteration["cg"]["history"][-1],
                "protection_gram_eigenvalues": iteration["protection_gram_eigenvalues"],
                "trials": trials,
            })
        snapshots = result["cost_snapshots"]
        phases = {
            "nonlinear_solver": stage_difference(snapshots["before_solver"], snapshots["after_solver"]),
            "fixed_readout_baseline": stage_difference(snapshots["after_solver"], snapshots["after_baseline"]),
            "independent_audit": stage_difference(snapshots["after_baseline"], snapshots["after_independent_audit"]),
        }
        points = audit["derivative_points"]
        cases.append({
            "name": result["name"],
            "status": solver["status"],
            "accepted_steps": solver["accepted_steps"],
            "required_checks": len(audit["checks"]),
            "independent_final_target_residual_l2": audit["independent_final_target_residual_l2"],
            "independent_final_protection_residual_l2": audit["independent_final_protection_residual_l2"],
            "independent_final_projected_gradient_l2": audit["independent_final_projected_gradient_l2"],
            "physical_edit_norm": solver["history"][-1]["physical_edit_norm"],
            "stored_coordinate_edit_summary": {
                "scope": "Scalar arithmetic on persisted parameter arrays only; not a new model evaluation.",
                "nonzero_coordinate_differences": sum(value != 0.0 for value in edits),
                "U_edit_l2": math.sqrt(math.fsum(value * value for value in edits[:15])),
                "V_edit_l2": math.sqrt(math.fsum(value * value for value in edits[15:24])),
                "bias_edit_l2": math.sqrt(math.fsum(value * value for value in edits[24:])),
            },
            "witness_edit_norm": fixture["witness_edit_norm"],
            "witness_protection_residual": fixture["witness_protection_residual"],
            "history": [
                {key: value for key, value in row.items()
                 if key in ("accepted_steps", "target_residual_l2", "protection_residual_l2",
                            "objective", "physical_edit_norm", "projected_gradient_l2")}
                for row in solver["history"]
            ],
            "iterations": steps,
            "independent_accepted_step_checks": audit["accepted_step_independent_checks"],
            "unique_derivative_point_count": len(points),
            "maximum_jvp_absolute_error": max(point["jvp_max_absolute_error"] for point in points),
            "maximum_vjp_absolute_error": max(point["vjp_max_absolute_error"] for point in points),
            "maximum_adjoint_dot_error": max(point["adjoint_dot_absolute_error"] for point in points),
            "maximum_scalar_forward_absolute_error": max(point["scalar_forward_max_absolute_error"] for point in points),
            "dense_reference_cache_bytes": audit["dense_reference_cache_bytes"],
            "maximum_normal_replay_difference": audit["maximum_normal_replay_difference"],
            "maximum_normal_map_reference_difference": audit["maximum_normal_map_reference_difference"],
            "protected_full_vocabulary_logit_gap": audit["protected_full_vocabulary_logit_gap"],
            "protected_softmax_probability_gap": audit["protected_softmax_probability_gap"],
            "strong_baseline": {key: value for key, value in result["baseline"].items() if key != "theta"},
            "independent_baseline_target_residual_l2": audit["independent_baseline_target_residual_l2"],
            "independent_baseline_protection_residual_l2": audit["independent_baseline_protection_residual_l2"],
            "baseline_constrained_stationarity_residual": audit["baseline_constrained_stationarity_residual"],
            "baseline_minimum_norm_residual": audit["baseline_minimum_norm_residual"],
            "stage_costs": phases,
        })

    for name, passed in results["fixed_guard_checks"]["checks"].items():
        assert type(passed) is bool
        checks.append({"scope": "fixed_guards", "name": name, "passed": passed})
    assert len(checks) == results["required_check_count"] == 58
    assert sum(row["passed"] for row in checks) == results["passed_check_count"] == 58
    source_files = ("outputs/RESULTS.json", "outputs/MEASURE.json", "outputs/FROZEN_INPUTS.json",
                    "outputs/SOURCE_HASHES.json", "SUPERVISOR_RECEIPT.json",
                    "../execution_v1/SUPERVISOR_RECEIPT.json")
    summary = {
        "schema": "hepta.pft.protected-matrix-free-postrun-review.v2",
        "analysis_scope": "Standard-library extraction from persisted artifacts; no model import, forward, derivative, solver, baseline or scientific rerun.",
        "source_artifacts": {name: source_identity(name) for name in source_files},
        "source_commit": receipt["source_commit"],
        "attempt_identity": {
            "v1_launches": prior["launch_count"], "v1_exit_code": prior["return_code"],
            "v1_status": "recording-layer failure; no persisted scientific result",
            "v2_launches": receipt["launch_count"], "v2_exit_code": receipt["return_code"],
            "total_scientific_process_launches": prior["launch_count"] + receipt["launch_count"],
            "same_predetermined_cases_replayed_after_encoding_repair": True,
            "independent_case_count_is_not_increased_by_replay": True,
        },
        "execution": results["execution"],
        "completed_case_count": results["completed_case_count"],
        "required_check_count": len(checks),
        "passed_check_count": sum(row["passed"] for row in checks),
        "aggregate_boolean_is_not_an_additional_check": True,
        "cases": cases,
        "scientific_ledger": measure["complete_scientific_ledger"],
        "internal_costs": {key: value for key, value in measure.items()
                           if key not in ("complete_scientific_ledger", "artifacts", "source_identity", "schema")},
        "external_costs": {key: receipt[key] for key in (
            "staging", "process_start_to_exit_wall_seconds", "child_user_cpu_seconds",
            "child_system_cpu_seconds", "postrun_artifact_hash_wall_seconds",
            "supervisor_wall_through_receipt_preparation_seconds", "scope")},
    }
    write_new("NAMED_CHECKS.json", {
        "schema": "hepta.pft.protected-matrix-free-named-checks.v2",
        "source_results": source_identity("outputs/RESULTS.json"),
        "required_count": len(checks), "passed_count": sum(row["passed"] for row in checks),
        "aggregate_is_not_an_additional_check": True,
        "coverage_note": "The stationary case accepts no steps; its per-step universal checks are vacuous. Actual correction and Armijo evidence is exercised by the reachable case. These are assertions, not independent scientific samples.",
        "checks": checks,
    })
    write_new("POSTRUN_SUMMARY.json", summary)
    print(json.dumps({"required_checks": len(checks), "passed_checks": sum(row["passed"] for row in checks),
                      "total_scientific_process_launches": 2, "model_evaluations_in_this_script": 0}))


if __name__ == "__main__":
    main()
