"""At most eight fixed-Q refinements; ideal F64 states, one final F32 artifact."""

import argparse
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback

import numpy as np
import scipy
from scipy.linalg import cho_factor, cho_solve

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ce_ray"))
sys.path.insert(0, str(HERE.parent / "ce_ray_experiment"))
import run_cache_ray as cache
from ce_ray import Ray, RayCell, RayObjective, interval_gap_bound, minimize_ray
from curvature_gap import constrained_matrix_gap
from preservation_projection import PreservationRows, metric_project

require = cache.require
SOURCE_NAMES = ("refine_cache.py", "PROTOCOL.json",
    "../ce_ray_experiment/run_cache_ray.py", "../ce_ray_experiment/PROTOCOL.json",
    "../ce_ray/ce_ray.py", "../ce_ray/curvature_gap.py",
    "../ce_ray/preservation_projection.py", "../field_spd/preservation_interval.py")


def array_sha(value):
    value = np.ascontiguousarray(value)
    digest = hashlib.sha256((str(value.dtype) + ":" + repr(value.shape) + "\n").encode())
    digest.update(value.tobytes())
    return digest.hexdigest()


def objective_on_segment(training, current, direction, protocol, ridge):
    ray = Ray(direction=direction, classes=training["classes"], base=current)
    cell = RayCell.from_compressed(ray=ray, hidden=training["hidden"],
        selected_parent_logits=training["class_logits"], outside_logsumexp=training["rest_logsumexp"],
        parent_target_logits=training["own_logits"], labels=training["labels"],
        protected_hidden=training["protected_hidden"], vocabulary=protocol["dimensions"]["vocabulary"])
    return RayObjective([cell], beta=protocol["beta"], ridge=ridge)


def optimality_state(training, point, q, features, rows, multipliers, ridge, beta, counters):
    wall, cpu = time.perf_counter(), time.process_time()
    gradient = cache.objective_gradient(training, point, ridge, beta)
    counters["full_objective_gradient_evaluations"] += 1
    slacks = rows.slacks(features @ point)
    require(bool(np.all(slacks >= 0.0)), "CE optimality-bound point has negative actual slack")
    require(multipliers.shape == slacks.shape and bool(np.all(multipliers >= 0.0)), "invalid CE optimality-bound multipliers")
    value = cache.objective_value(training, point, ridge, beta)
    zero = np.zeros_like(multipliers)
    optimality_bounds = {"zero_dual": asdict(constrained_matrix_gap(gradient, q, primal_value=value["regularized_ce"]))}
    counters["CE_matrix_gap_helper_calls"] += 1
    chosen, selected = "zero_dual", zero
    if np.any(multipliers != 0.0):
        adjoint = features.T @ rows.adjoint(multipliers)
        optimality_bounds["latest_projection_dual"] = asdict(constrained_matrix_gap(
            gradient, q, multipliers=multipliers[rows.active], constraint_slacks=slacks[rows.active],
            constraint_adjoint=adjoint, primal_value=value["regularized_ce"]))
        counters["CE_matrix_gap_helper_calls"] += 1
        if optimality_bounds["latest_projection_dual"]["gap_upper_diagnostic"] < optimality_bounds["zero_dual"]["gap_upper_diagnostic"]:
            chosen, selected = "latest_projection_dual", multipliers
    gap = optimality_bounds[chosen]["gap_upper_diagnostic"]
    arrays = {"E": point.copy(), "gradient": gradient.copy(), "slacks": slacks.copy(),
              "selected_multipliers": selected.copy(), "latest_projection_multipliers": multipliers.copy()}
    report = dict(value, full_constrained_writable_gap_diagnostic=gap, optimality_bound_used=chosen,
        optimality_bounds=optimality_bounds, raw_objective_gradient_norm=float(np.linalg.norm(gradient)),
        minimum_variable_constraint_slack=float(slacks[rows.active].min()) if np.any(rows.active) else None,
        minimum_immutable_constraint_slack=float(rows.immutable_slacks.min()) if len(rows.immutable_slacks) else None,
        all_actual_slacks_nonnegative=True, array_sha256={name: array_sha(value) for name, value in arrays.items()},
        gradient_definition="complete-vocabulary regularized CE gradient before adding the constraint adjoint",
        same_point_gradient_slack_and_adjoint=True,
        wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu)
    return report, arrays


def projection_metadata(result):
    return {key: value for key, value in asdict(result).items() if key not in ("point", "multipliers", "slacks")}


def refine(training, calibration, initial, protocol, state_sink=None):
    wall, cpu = time.perf_counter(), time.process_time()
    training, calibration, current = cache.validated_arrays(training, calibration, initial, protocol["dimensions"])
    current = current.copy()
    parent_nll = cache.parent_nll_check(training)
    _, parent_gradient_error = cache.checked_parent_gradient(training)
    ridge = cache.ridge_parameter(training, protocol["rho"])
    q = cache.quadratic_matrix(training, ridge, protocol["beta"])
    q_factor = cho_factor(q, lower=True, check_finite=True)
    features, parent_logits = calibration["protection_hidden"], calibration["protection_logits"]
    winners = parent_logits.argmax(axis=1)
    require(all(np.count_nonzero(parent_logits[i] == parent_logits[i, winner]) == 1 for i, winner in enumerate(winners)), "parent winner must be unique")
    rows = PreservationRows(parent_logits=parent_logits, classes=training["classes"],
                            margin=2.0 * protocol["epsilon"] + protocol["tau"])
    require(rows.feasible(features @ current), "registered ideal starting point is not actually feasible")
    zero_anchor = np.zeros_like(current)
    zero_is_strict = bool(np.all(rows.slacks(features @ zero_anchor)[rows.active] > 0.0))
    multipliers = np.zeros((rows.rows, rows.columns))
    counters = {"proposal_Q_factorizations": 1, "proposal_Q_solve_calls": 0,
                "initial_Q_validation_cholesky_calls": 1, "parent_oracle_gradient_evaluations": 1,
                "full_objective_gradient_evaluations": 0, "CE_matrix_gap_helper_calls": 0,
                "structured_projection_calls": 0, "structured_projection_iterations": 0,
                "ray_objective_evaluations": 0}
    states, steps = [], []
    state, arrays = optimality_state(training, current, q, features, rows, multipliers, ridge, protocol["beta"], counters)
    state["state_index"] = 0
    if state_sink is not None:
        state["artifact"] = state_sink(0, arrays)
    states.append(state)
    status = "initial_gap_satisfied" if state["full_constrained_writable_gap_diagnostic"] <= protocol["full_gap_tolerance"] else "iteration_limit"
    for iteration in range(1, protocol["max_steps"] + 1):
        if states[-1]["full_constrained_writable_gap_diagnostic"] <= protocol["full_gap_tolerance"]:
            break
        step_wall, step_cpu = time.perf_counter(), time.process_time()
        gradient = arrays["gradient"]
        target = current - protocol["eta"] * cho_solve(q_factor, gradient, check_finite=True)
        counters["proposal_Q_solve_calls"] += 1
        require(bool(np.all(np.isfinite(target))), "nonfinite Q proposal")
        check_wall = time.perf_counter()
        target_slacks = rows.slacks(features @ target)
        feasible = bool(np.all(target_slacks >= 0.0))
        projection_check_seconds = time.perf_counter() - check_wall
        step = {"iteration": iteration, "source_state": iteration - 1,
                "target_array_sha256": array_sha(target), "target_feasible": feasible,
                "target_minimum_variable_slack": float(target_slacks[rows.active].min()) if np.any(rows.active) else None,
                "projection_feasibility_check_wall_seconds": projection_check_seconds}
        if feasible:
            projected = target
            multipliers = np.zeros_like(multipliers)
            step["projection"] = {"status": "feasible_target_bypass", "iterations": 0,
                "numerical_converged": True, "gap_upper_diagnostic": 0.0, "solver_called": False}
        else:
            anchor = zero_anchor if zero_is_strict else current
            require(bool(np.all(rows.slacks(features @ anchor)[rows.active] > 0.0)), "structured projection requires a verified strict anchor; no constraint relaxation")
            projection_wall, projection_cpu = time.perf_counter(), time.process_time()
            projected_result = metric_project(target, q, features, rows, anchor=anchor,
                rho=protocol["projection_penalty"], max_iterations=protocol["projection_max_iterations"],
                gap_tolerance=protocol["projection_gap_tolerance"])
            counters["structured_projection_calls"] += 1
            counters["structured_projection_iterations"] += projected_result.iterations
            projected, multipliers = projected_result.point, projected_result.multipliers
            require(rows.feasible(features @ projected), "projection returned negative actual slack")
            step["projection"] = dict(projection_metadata(projected_result), solver_called=True,
                wall_seconds=time.perf_counter() - projection_wall, cpu_seconds=time.process_time() - projection_cpu,
                multipliers_are_already_penalty_scaled=True)
            if not projected_result.numerical_converged:
                updated, arrays = optimality_state(training, current, q, features, rows, multipliers, ridge, protocol["beta"], counters)
                updated["state_index"] = iteration
                if state_sink is not None:
                    updated["artifact"] = state_sink(iteration, arrays)
                states.append(updated)
                step.update(accepted=False, ray=None, reason="projection_gap_not_closed",
                            wall_seconds=time.perf_counter() - step_wall, cpu_seconds=time.process_time() - step_cpu)
                steps.append(step)
                status = "current_point_bound_satisfied_after_projection" if updated["full_constrained_writable_gap_diagnostic"] <= protocol["full_gap_tolerance"] else "projection_gap_not_closed"
                break
        direction = projected - current
        ray = objective_on_segment(training, current, direction, protocol, ridge)
        solved = minimize_ray(ray, lower=0.0, upper=1.0, x_tolerance=0.0,
            gap_tolerance=protocol["ray_gap_tolerance"], max_iterations=protocol["ray_max_iterations"])
        counters["ray_objective_evaluations"] += solved.evaluations
        step["ray"] = asdict(solved)
        proposed = current + solved.alpha * direction
        proposed_slacks = rows.slacks(features @ proposed)
        candidate_value = cache.objective_value(training, proposed, ridge, protocol["beta"])
        direct_error = abs(candidate_value["regularized_ce"] - solved.value)
        step["direct_vs_ray_objective_error"] = direct_error
        step["actual_candidate_minimum_variable_slack"] = float(proposed_slacks[rows.active].min()) if np.any(rows.active) else None
        reason = None
        if not solved.numerical_converged or solved.gap_upper_diagnostic > protocol["ray_gap_tolerance"]:
            reason = "ray_gap_not_closed"
        elif np.any(proposed_slacks < 0.0):
            reason = "floating_point_candidate_infeasible"
        elif direct_error > protocol["objective_agreement_tolerance"] * max(1.0, abs(solved.value)):
            reason = "actual_candidate_objective_disagrees_with_ray"
        elif candidate_value["regularized_ce"] > states[-1]["regularized_ce"] + protocol["nonincrease_tolerance"] * max(1.0, abs(states[-1]["regularized_ce"])):
            reason = "actual_candidate_objective_increased"
        if reason is None:
            current = proposed
            step.update(accepted=True, accepted_alpha=solved.alpha, accepted_ray_gap_diagnostic=solved.gap_upper_diagnostic)
        else:
            accepted_eval = ray.evaluate(0.0)
            counters["ray_objective_evaluations"] += 1
            step.update(accepted=False, accepted_alpha=0.0, reason=reason,
                accepted_ray_gap_diagnostic=interval_gap_bound(0.0, accepted_eval.derivative, 0.0, 1.0, ray.curvature_lower))
        state, arrays = optimality_state(training, current, q, features, rows, multipliers, ridge, protocol["beta"], counters)
        state["state_index"] = iteration
        if state_sink is not None:
            state["artifact"] = state_sink(iteration, arrays)
        states.append(state)
        step.update(wall_seconds=time.perf_counter() - step_wall, cpu_seconds=time.process_time() - step_cpu)
        steps.append(step)
        if state["full_constrained_writable_gap_diagnostic"] <= protocol["full_gap_tolerance"]:
            status = "full_constrained_gap_satisfied"
            break
        if reason is not None:
            status = reason
            break
    return {"complete": True, "status": status, "full_gap_target_met": states[-1]["full_constrained_writable_gap_diagnostic"] <= protocol["full_gap_tolerance"],
            "states": states, "steps": steps, "counters": counters, "ridge": ridge,
            "parent_oracle": dict(parent_nll, parent_gradient_frobenius_error=parent_gradient_error),
            "fixed_constraint_parent_winners": winners.tolist(), "fixed_gamma": 2 * protocol["epsilon"] + protocol["tau"],
            "constraint_active_slots": int(rows.active.sum()), "constant_immutable_constraints": len(rows.immutable_slacks),
            "raw_gradient_zero_is_not_stopping_criterion": True, "rounding_enclosed": False,
            "wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu}, current


def admit(path, expected, identities):
    path = cache.regular_input(path)
    actual = cache.sha(path)
    require(actual == expected, "SHA256 mismatch: " + str(path))
    identities[str(path)] = {"sha256": actual, "file_bytes": path.stat().st_size}
    return path


def save_arrays(path, arrays):
    with Path(path).open("xb") as stream:
        np.savez_compressed(stream, **arrays)
    with np.load(path, allow_pickle=False) as saved:
        require(set(saved.files) == set(arrays), "artifact keys changed on readback")
        for name, value in arrays.items():
            actual = saved[name]
            require(actual.shape == value.shape and actual.dtype == value.dtype and actual.tobytes() == value.tobytes(), "artifact word readback mismatch: " + name)
    return {"filename": Path(path).name, "sha256": cache.sha(path), "file_bytes": Path(path).stat().st_size,
            "array_bytes": sum(value.nbytes for value in arrays.values()), "exact_readback_verified": True}


def final_installation(training, calibration, ideal, classes, parent_rows, multipliers, protocol):
    wall, cpu = time.perf_counter(), time.process_time()
    # This is the only parameter-update F32 conversion in the refinement run.
    installed_rows = np.asarray(parent_rows.astype(np.float64) + ideal.T, dtype=np.float32)
    require(bool(np.all(np.isfinite(installed_rows))), "final F32 artifact overflowed")
    effective = (installed_rows.astype(np.float64) - parent_rows.astype(np.float64)).T.copy()
    ridge = cache.ridge_parameter(training, protocol["rho"])
    q = cache.quadratic_matrix(training, ridge, protocol["beta"])
    features = calibration["protection_hidden"]
    rows = PreservationRows(calibration["protection_logits"], classes, margin=2 * protocol["epsilon"] + protocol["tau"])
    slacks = rows.slacks(features @ effective)
    feasible = bool(np.all(slacks >= 0.0))
    value = cache.objective_value(training, effective, ridge, protocol["beta"])
    diagnostic_counts = {"full_objective_gradient_evaluations": 0, "CE_matrix_gap_helper_calls": 0}
    if feasible:
        optimality_report, _ = optimality_state(training, effective, q, features, rows, multipliers, ridge, protocol["beta"], diagnostic_counts)
    else:
        gradient = cache.objective_gradient(training, effective, ridge, protocol["beta"])
        optimality_report = {"full_constrained_writable_gap_diagnostic": None,
            "unconstrained_zero_dual_gap": asdict(constrained_matrix_gap(gradient, q, primal_value=value["regularized_ce"])),
            "reason": "effective F32 update has negative actual cached-feature constraint slack"}
        diagnostic_counts.update(full_objective_gradient_evaluations=1, CE_matrix_gap_helper_calls=1)
    return {"installed_rows": installed_rows, "installed_delta": effective}, {
        "actual_cached_feature_constraints_feasible": feasible, "optimality_report": optimality_report,
        "objective": value, "maximum_parameter_rounding_error": float(np.max(np.abs(effective - ideal))),
        "panels": {panel: cache.panel_metrics(calibration[panel + "_hidden"], calibration[panel + "_logits"], effective, classes) for panel in ("adaptation", "protection")},
        "parameter_update_rounding_operations": 1, "parent_storage_dtype": "F16", "parent_runtime_rows_dtype": "F32",
        "model_installation_performed": False, "model_forward_performed": False, "cached_feature_surrogate_only": True,
        "counters": diagnostic_counts, "wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu}


def execute(args):
    wall, cpu = time.perf_counter(), time.process_time()
    output = Path(args.out)
    require(output.is_absolute(), "absolute output directory required")
    output.mkdir(parents=True, exist_ok=False)
    identities = {}
    stage = "source_admission"
    last_arrays = {}
    try:
        protocol = json.loads((HERE / "PROTOCOL.json").read_text())
        manifest_path = admit(HERE / "SOURCE_FREEZE.json", args.source_manifest_sha256, identities)
        manifest = json.loads(manifest_path.read_text())
        require(manifest["schema"] == "pft.metric-refinement.source-freeze.v1" and set(manifest["files"]) == set(SOURCE_NAMES), "source freeze schema/set mismatch")
        for name in SOURCE_NAMES:
            admit(HERE / name, manifest["files"][name], identities)
        for name, digest in protocol["dependency_sha256"].items():
            require(manifest["files"][name] == digest, "frozen dependency mismatch")
        cache.write_json(output / "STARTED.json", {"protocol_id": protocol["id"], "source_manifest_sha256": args.source_manifest_sha256,
            "final_data_allowed": False, "model_forward_allowed": False})
        stage = "cache_admission"
        role_paths = {"training": args.training_cache, "calibration": args.calibration_cache,
                      "initial": args.initial_candidate, "parent_model": args.parent_model,
                      "reference_result": args.reference_result}
        for role, path in role_paths.items():
            admit(path, protocol["inputs"][role]["sha256"], identities)
            if "file_bytes" in protocol["inputs"][role]:
                require(Path(path).stat().st_size == protocol["inputs"][role]["file_bytes"], "input size mismatch: " + role)
        reference = json.loads(Path(args.reference_result).read_text())
        require(reference["protocol_id"] == protocol["reference_protocol_id"] and reference["complete"] is True, "reference cache result mismatch")
        artifact = reference["proposals"]["Q_parent_gradient"]["candidate_artifact"]
        require(artifact["sha256"] == protocol["inputs"]["initial"]["sha256"], "initial candidate is not the registered Q ray")
        loaded = {}
        for role in ("training", "calibration", "initial"):
            with np.load(role_paths[role], allow_pickle=False) as archive:
                loaded[role] = {key: archive[key].copy() for key in archive.files}
        raw_initial = loaded["initial"]
        require(set(raw_initial) == {"delta", "classes", "installed_delta", "installed_rows"}, "registered initial artifact schema mismatch")
        # Ignore the reference rounded update when defining the initial ideal state.
        initial = {name: raw_initial[name] for name in ("delta", "classes")}
        training, calibration, initial_point = cache.validated_arrays(loaded["training"], loaded["calibration"], initial, protocol["dimensions"])
        require(raw_initial["installed_rows"].dtype == np.dtype("float32") and raw_initial["installed_rows"].shape == initial_point.T.shape, "initial reference F32 rows schema mismatch")
        require(raw_initial["installed_delta"].dtype == np.dtype("float64") and raw_initial["installed_delta"].shape == initial_point.shape, "initial reference effective delta schema mismatch")

        def sink(index, arrays):
            require(all(value.dtype == np.dtype("float64") for value in arrays.values()), "intermediate state must remain F64")
            last_arrays.clear()
            last_arrays.update(arrays)
            return save_arrays(output / ("STATE_" + str(index).zfill(3) + ".npz"), arrays)

        stage = "ideal_metric_refinement"
        report, ideal = refine(training, calibration, initial, protocol, state_sink=sink)
        cache.write_json(output / "IDEAL_REFINEMENT.json", report)
        stage = "single_final_f32_artifact"
        parent_rows = cache.read_parent_rows(args.parent_model, training["classes"], protocol["dimensions"]["vocabulary"], protocol["dimensions"]["features"])
        rounded, rounding_report = final_installation(training, calibration, ideal, training["classes"], parent_rows,
                                                     last_arrays["latest_projection_multipliers"], protocol)
        candidate = {"delta": ideal, "classes": training["classes"].copy(), **rounded}
        final_artifact = save_arrays(output / "Q_METRIC_REFINED_RAY_CANDIDATE.npz", candidate)
        panels = {}
        for name, delta in (("parent", np.zeros_like(ideal)), ("initial_Q_ray_ideal", initial_point), ("refined_ideal", ideal)):
            panels[name] = {panel: cache.panel_metrics(calibration[panel + "_hidden"], calibration[panel + "_logits"], delta, training["classes"]) for panel in ("adaptation", "protection")}
        stage = "immutable_input_recheck"
        for path, info in identities.items():
            require(cache.sha(cache.regular_input(path)) == info["sha256"], "input/source changed during execution")
        result = {"protocol_id": protocol["id"], "complete": True, "refinement": report,
            "initial_reference_full_gap": reference["proposals"]["Q_parent_gradient"]["arms"]["constrained"]["unconstrained_writable_head_gap"]["gap_upper_diagnostic"],
            "initial_state_uses_ideal_delta": True, "intermediate_parameter_rounding": False,
            "final_installation_diagnostic": rounding_report, "candidate_artifact": final_artifact,
            "ideal_calibration_panels": panels, "input_and_source_identities": identities,
            "environment": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
                "thread_environment": {name: os.environ.get(name) for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}},
            "cost": {"wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu,
                "admitted_file_bytes": sum(info["file_bytes"] for info in identities.values()),
                "loaded_numpy_bytes": sum(value.nbytes for data in loaded.values() for value in data.values()),
                "initial_Q_direction_and_ray_cost_included": False,
                "reference_cache_cost": reference["cost"],
                "scope": "incremental refinement from the previously computed frozen Q-ray ideal delta: all current admissions, Q proposals, projections, gradient/gap checks, scalar solves, ideal F64 state artifacts, final F32 artifact and panels; excludes prior Q direction/ray generation and prior cache/model extraction"},
            "winner_selected": False, "fresh_holdout_claim": False, "final_data_loaded": False,
            "model_forward_performed": False, "deployment_claim": False,
            "scope": "fixed 128x846 writable head and fixed cached features; no full-LLM inverse-weight solution"}
        cache.write_json(output / "METRIC_REFINEMENT_RESULT.json", result)
        return result
    except Exception as error:
        cache.write_json(output / "FAILED.json", {"complete": False, "stage": stage, "error_type": type(error).__name__,
            "error": str(error), "traceback": traceback.format_exc(), "state_files_present": sorted(path.name for path in output.glob("STATE_*.npz")),
            "wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu})
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("training-cache", "calibration-cache", "initial-candidate", "parent-model", "reference-result", "source-manifest-sha256", "out"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    result = execute(args)
    print(json.dumps({"protocol_id": result["protocol_id"], "full_gap_target_met": result["refinement"]["full_gap_target_met"], "out": args.out}))


if __name__ == "__main__":
    main()



