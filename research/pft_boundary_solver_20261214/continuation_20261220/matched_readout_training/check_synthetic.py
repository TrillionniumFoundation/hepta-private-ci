"""Synthetic-only functional checks. Does not open saved cases or checkpoints."""
from dataclasses import replace
import hashlib
import copy
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from matched_readout import (ARMS, REGISTERED_SETTINGS, prepare_problem, target_cache,
                             solve_svd, initialize_torch, solve_lbfgs, solve_arm,
                             same_quality, candidate_metrics, norm_f)
from run_registered_study import summarize

HERE = Path(__file__).resolve().parent
records = []


def check(name, condition, **details):
    records.append({"name": name, "passed": bool(condition), **details})
    if not condition:
        raise AssertionError(name)


def rejects(name, function):
    try:
        function()
    except (ValueError, FloatingPointError):
        check(name, True)
        return
    check(name, False)


# New process proves import/check preparation does not initialize Torch.
probe = subprocess.run([sys.executable, "-c",
                        "import sys; import matched_readout; print('torch' in sys.modules)"],
                       cwd=HERE, capture_output=True, text=True, check=True)
check("module_import_does_not_import_torch", probe.stdout.strip() == "False")

rng = np.random.default_rng(2026122007)
H = rng.normal(size=(5, 13))
P = rng.normal(size=(3, 13))
R = rng.normal(size=(5, 4))
problem = prepare_problem(H, P, R)
cache = target_cache(problem)
direct, direct_algorithm = solve_svd(problem, cache)
# Independent joint-constraint QR solution: no protected-design pseudoinverse.
joint = np.vstack([H, P])
right = np.vstack([R, np.zeros((P.shape[0], R.shape[1]))])
q, triangular = np.linalg.qr(joint.T, mode="reduced")
reference_qr = q @ np.linalg.solve(triangular.T, right)
check("svd_matches_independent_joint_QR", norm_f(direct - reference_qr) < 2e-12,
      max_abs_difference=float(np.max(np.abs(direct - reference_qr))))
check("original_equations_and_protection", np.max(np.abs(H @ direct - R)) < 2e-12
      and np.max(np.abs(P @ direct)) < 2e-12)
check("shared_preconditioner_orthonormalizes_actual_design",
      np.max(np.abs((problem["A"] @ cache["B"]).T @ (problem["A"] @ cache["B"]) - np.eye(5))) < 3e-12)
_, _, joint_vh = np.linalg.svd(joint, full_matrices=True)
null_addition = joint_vh[8:].T @ rng.normal(size=(5, 4))
check("minimum_energy_against_independent_feasible_perturbation",
      np.max(np.abs(joint @ null_addition)) < 3e-12
      and norm_f(direct + null_addition) ** 2 > norm_f(direct) ** 2)

torch, backend = initialize_torch()
protocol = json.loads((HERE / "PROTOCOL.json").read_text())
check("installed_LBFGS_matches_registered_source", backend["torch_version"] == protocol["optimizer"]["torch_version"]
      and backend["lbfgs_source_sha256"] == protocol["optimizer"]["torch_lbfgs_source_sha256"], **backend)

arm_reports = {}
for arm in ARMS:
    U, report = solve_arm(H, P, R, arm)
    arm_reports[arm] = report
    check(f"{arm}_common_quality", report["quality"]["same_boundary_and_minimum_norm_quality"],
          boundary_max_abs=report["quality"].get("metrics", {}).get("boundary_max_abs"),
          termination=report["algorithm"].get("termination"),
          closure_calls=report["algorithm"]["closure_calls"])
    check(f"{arm}_matches_joint_QR", U is not None and norm_f(U - reference_qr) < 1e-6)
    check(f"{arm}_full_pipeline_not_claimed", report["full_pipeline_speedup"] is None
          and report["full_pipeline_cost_complete"] is False)
    expected_warmup = 0 if arm == "svd" else 2
    check(f"{arm}_fixed_warmup_counted_and_separate",
          report["backend"]["numpy_svd_warmup_calls"] == 1
          and report["backend"]["backend_warmup_closure_calls"] == expected_warmup
          and report["backend"]["backend_warmup_backward_calls"] == expected_warmup
          and report["all_closure_calls_including_backend_warmup"] == report["algorithm"]["closure_calls"] + expected_warmup
          and report["all_backward_calls_including_backend_warmup"] == report["algorithm"]["backward_calls"] + expected_warmup)
    if arm != "svd":
        algorithm = report["algorithm"]
        check(f"{arm}_all_backward_calls_counted", algorithm["closure_calls"] == algorithm["backward_calls"]
              == algorithm["backward_calls_completed"] == len(algorithm["trace"])
              == algorithm["torch_optimizer_func_evals"])

# Independent derivative check in the actual original-A shared coordinates.
Z = rng.normal(size=(5, 4))
z_tensor = torch.tensor(Z, dtype=torch.float64, requires_grad=True)
a_tensor = torch.tensor(problem["A"], dtype=torch.float64)
b_tensor = torch.tensor(cache["B"], dtype=torch.float64)
r_tensor = torch.tensor(R, dtype=torch.float64)
loss = 0.5 * ((a_tensor @ (b_tensor @ z_tensor) - r_tensor) ** 2).sum()
loss.backward()
analytical = cache["B"].T @ problem["A"].T @ (problem["A"] @ (cache["B"] @ Z) - R)
check("autograd_original_objective_gradient", np.max(np.abs(z_tensor.grad.numpy() - analytical)) < 1e-12)
finite_difference_errors = []
for row, col in ((0, 0), (2, 1), (4, 3)):
    plus, minus = Z.copy(), Z.copy()
    plus[row, col] += 1e-6
    minus[row, col] -= 1e-6
    def objective(value):
        return 0.5 * np.sum((problem["A"] @ (cache["B"] @ value) - R) ** 2)
    finite_difference_errors.append(abs((objective(plus) - objective(minus)) / 2e-6 - analytical[row, col]))
check("autograd_gradient_finite_difference", max(finite_difference_errors) < 1e-7,
      max_difference=max(finite_difference_errors))

limited = replace(REGISTERED_SETTINGS, lbfgs_max_eval=1)
candidate, failed = solve_lbfgs(problem, None, arm="lbfgs_native", torch=torch, settings=limited)
check("hard_budget_exception_discards_trial_candidate", candidate is None
      and failed["closure_calls"] == 1 and failed["backward_calls"] == 1
      and failed.get("candidate_discarded_and_parameter_reset_to_zero") is True,
      failure=failed["failure"])
failed_quality = same_quality(problem, cache, candidate, direct, algorithm_failure=failed["failure"])
check("failed_candidate_cannot_match_quality", not failed_quality["same_boundary_and_minimum_norm_quality"])

# A declared finite stop must not be reported as boundary success.
bad_H = np.diag([1.0, 1e-8])
bad_P = np.empty((0, 2))
bad_R = np.ones((2, 1))
bad_problem = prepare_problem(bad_H, bad_P, bad_R)
bad_cache = target_cache(bad_problem)
bad_direct, _ = solve_svd(bad_problem, bad_cache)
one_step = replace(REGISTERED_SETTINGS, lbfgs_max_iter=1)
stopped, stopped_report = solve_lbfgs(bad_problem, None, arm="lbfgs_native", torch=torch, settings=one_step)
stopped_quality = same_quality(bad_problem, bad_cache, stopped, bad_direct, settings=one_step)
check("finite_iteration_failure_is_visible", stopped is not None
      and not stopped_quality["same_boundary_and_minimum_norm_quality"]
      and stopped_report["termination"] == "iteration_limit_without_gradient_tolerance")
white, white_report = solve_lbfgs(bad_problem, bad_cache, arm="lbfgs_shared_svd", torch=torch)
check("strong_preconditioned_control_handles_synthetic_scale",
      same_quality(bad_problem, bad_cache, white, bad_direct)["same_boundary_and_minimum_norm_quality"],
      closure_calls=white_report["closure_calls"])

# Truncation cannot silently become an exact original problem claim.
trunc_problem = prepare_problem(np.diag([1.0, 1e-14]), np.empty((0, 2)), np.array([[1.0], [0.0]]))
trunc_cache = target_cache(trunc_problem)
trunc_direct, _ = solve_svd(trunc_problem, trunc_cache)
trunc_quality = same_quality(trunc_problem, trunc_cache, trunc_direct, trunc_direct)
check("truncated_nonzero_direction_excludes_matched_ratio", not trunc_quality["numerical_rank_eligible"]
      and not trunc_quality["same_boundary_and_minimum_norm_quality"])
rank_problem = prepare_problem(np.array([[0., 1., 0.]]), np.array([[1., 0., 0.], [2., 0., 0.]]), np.ones((1, 1)))
rank_cache = target_cache(rank_problem)
rank_direct, _ = solve_svd(rank_problem, rank_cache)
check("dependent_P_excludes_primary_rank_claim",
      not same_quality(rank_problem, rank_cache, rank_direct, rank_direct)["numerical_rank_eligible"])
inconsistent_problem = prepare_problem(np.array([[1., 0.], [1., 0.]]), np.empty((0, 2)), np.array([[1.], [2.]]))
inconsistent_cache = target_cache(inconsistent_problem)
inconsistent, _ = solve_svd(inconsistent_problem, inconsistent_cache)
inconsistent_metrics = candidate_metrics(inconsistent_problem, inconsistent)
check("infeasible_boundary_retains_nonzero_residual", abs(inconsistent_metrics["objective"] - 0.25) < 1e-12
      and not same_quality(inconsistent_problem, inconsistent_cache, inconsistent, inconsistent)["same_boundary_and_minimum_norm_quality"])
locked_problem = prepare_problem(np.eye(2), np.eye(2), np.ones((2, 1)))
locked_cache = target_cache(locked_problem)
locked, locked_report = solve_lbfgs(locked_problem, locked_cache, arm="lbfgs_shared_svd", torch=torch)
check("zero_free_dimension_not_fabricated_optimizer_run", locked_report["closure_calls"] == 0
      and np.array_equal(locked, np.zeros((2, 1))) and locked_report["termination"] == "zero_dimensional_subproblem")

rejects("nonfinite_input_refused", lambda: prepare_problem(np.array([[np.nan]]), np.empty((0, 1)), np.ones((1, 1))))
rejects("complex_input_refused", lambda: prepare_problem(np.array([[1j]]), np.empty((0, 1)), np.ones((1, 1))))
rejects("empty_writable_dimension_refused", lambda: prepare_problem(np.ones((1, 2)), np.empty((0, 2)), np.empty((1, 0))))

# Pure synthetic receipts exercise no actual saved data and launch no workers.
receipts = []
for case_id in ("case_01", "case_02", "case_03"):
    for arm, cost in (("svd", 2.0), ("lbfgs_native", 6.0), ("lbfgs_shared_svd", 4.0)):
        for repetition in range(3):
            digest = hashlib.sha256(case_id.encode()).hexdigest()
            criteria = {key: True for key in ("boundary_max_abs_pass", "boundary_relative_frobenius_pass",
                "original_protection_pass", "reference_boundary_max_abs_pass",
                "reference_boundary_relative_frobenius_pass", "reference_original_protection_pass",
                "update_relative_difference_pass", "energy_relative_difference_pass", "objective_gap_pass")}
            costs = {key: {"wall_seconds": 0.0, "cpu_seconds": 0.0} for key in (
                "backend_initialization", "common_P_nullspace_setup", "target_SVD_used_by_optimizer",
                "optimizer_and_reconstruction", "target_SVD_only_for_comparison_validation",
                "common_numerical_validation", "conditional_solve", "array_computation_including_comparison_validation")}
            for key in ("optimizer_and_reconstruction", "conditional_solve", "array_computation_including_comparison_validation"):
                costs[key] = {"wall_seconds": cost, "cpu_seconds": cost / 2}
            receipts.append({"case_id": case_id, "arm": arm, "repetition": repetition,
                             "scientific_success": True, "worker_complete": True, "returncode": 0,
                             "worker_result": {"result": {
                                 "schema": "pft.matched-readout-arm.v1", "arm": arm,
                                 "quality": {"same_boundary_and_minimum_norm_quality": True,
                                     "numerical_rank_eligible": True, "candidate_available": True,
                                     "algorithm_completed_without_failure": True, "criteria": criteria},
                                 "algorithm": {"failure": None, "candidate_available": True},
                                 "input_sha256": {key: digest for key in ("H", "P", "R")},
                                 "prepared_sha256": {key: digest for key in ("A", "N")},
                                 "cache_sha256": {key: digest for key in ("left", "B", "singular_values")},
                                 "costs": costs, "full_pipeline_cost_complete": False, "full_pipeline_speedup": None}}})
summary = summarize(receipts)
check("all_fixed_repetitions_required_for_descriptive_ratio", summary["all_primary_pairs_matched"]
      and all(c["conditional_wall_ratio"] == (2.0 if c["primary"] else 3.0) for c in summary["comparisons"]))
failed_receipts = copy.deepcopy(receipts)
failed_receipts[6]["scientific_success"] = False
failed_summary = summarize(failed_receipts)
check("one_failed_repetition_blocks_entire_primary_case_ratio",
      failed_summary["comparisons"][0]["conditional_wall_ratio"] is None
      and not failed_summary["all_primary_pairs_matched"])
changed_receipts = copy.deepcopy(receipts)
changed_receipts[6]["worker_result"]["result"]["prepared_sha256"]["A"] = "0" * 64
check("different_prepared_information_cannot_be_matched",
      summarize(changed_receipts)["comparisons"][0]["conditional_wall_ratio"] is None)
check("missing_worker_cannot_be_averaged_away", not summarize(receipts[:-1])["all_primary_pairs_matched"])
check("summary_never_reports_full_pipeline_speedup", summary["full_pipeline_speedup"] is None
      and all(c["full_pipeline_speedup"] is None for c in summary["comparisons"]))

result = {"schema": "pft.matched-readout-synthetic-checks.v1", "all_passed": all(r["passed"] for r in records),
          "count": len(records), "records": records,
          "actual_saved_case_arrays_read": 0, "checkpoint_reads": 0, "actual_model_calls": 0,
          "synthetic_seed": 2026122007,
          "source_sha256": {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest()
                            for name in ("matched_readout.py", "run_registered_arrays.py", "run_registered_study.py", "PROTOCOL.json", "check_synthetic.py")},
          "synthetic_timings_are_not_performance_results": True}
(HERE / "SYNTHETIC_CHECK_RESULTS.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
print(json.dumps({"all_passed": result["all_passed"], "count": result["count"],
                  "actual_saved_case_arrays_read": 0, "actual_model_calls": 0}))
