"""Read-only numerical replay of a completed frozen four-state learning run.

This executes no optimizer. Adam arithmetic and every GN acceptance decision
are reconstructed independently from the retained trace. Both recorded
gradient directions are checked using forward sensitivities in the frozen
actual-N6 core; QP quality uses independent rational tangent bounds.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import time
import traceback

for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_name] = "1"
import numpy as np

from independent_box_qp4_bounds import tangent_bounds
from smooth_learning_core import SharedSmoothFlow, normalized_from_theta, theta_from_normalized

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PROTOCOL_SHA = "9ca200cbc9a3b9d7fe9ba918a3ff84512fe80afa0f7c9bc6c9d7e1de80ebed34"
MANIFEST_SHA = "ce61a3d042416ea9c2a0ab8b64e0b645ed6d1ce6386c75cfc29cfff475af153b"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def gate(value, baseline, specification):
    return bool(value <= specification["normalized_mse_max"]
                and value <= baseline * specification["fraction_of_initial_mse_max"])


class Auditor:
    def __init__(self):
        self.maximum = {}
        self.comparisons = {}

    def close(self, key, actual, recorded, tolerance=1e-11):
        actual, recorded = np.asarray(actual, dtype=float), np.asarray(recorded, dtype=float)
        if actual.shape != recorded.shape or not np.isfinite(actual).all() or not np.isfinite(recorded).all():
            raise ValueError("finite matching replay shape required: " + key)
        error = float(np.max(np.abs(actual - recorded)))
        self.maximum[key] = max(self.maximum.get(key, 0.), error)
        self.comparisons[key] = self.comparisons.get(key, 0) + 1
        if error > tolerance:
            raise ValueError(key + " replay disagreement: " + str(error))


def verify(args):
    started = time.perf_counter()
    protocol_path = HERE / "smooth_identification_protocol_v1.json"
    manifest_path = HERE / "smooth_identification_payload_manifest_v1.json"
    if sha(protocol_path) != PROTOCOL_SHA or sha(manifest_path) != MANIFEST_SHA or sha(args.result) != args.expected_result_sha:
        raise ValueError("frozen protocol, manifest or official result identity")
    protocol, manifest, result = [json.loads(path.read_text()) for path in (protocol_path, manifest_path, args.result)]
    # Packaging sorts archive object keys. The payload writes that same
    # manifest object with this sorted insertion order, so its raw SHA differs
    # from the source manifest while every source identity remains identical.
    runtime_manifest = json.loads(json.dumps(manifest, sort_keys=True))
    runtime_manifest_bytes = (json.dumps(runtime_manifest, indent=2) + "\n").encode()
    runtime_manifest_sha = hashlib.sha256(runtime_manifest_bytes).hexdigest()
    if (result["source_sha256"]["manifest"] != runtime_manifest_sha
            or result["source_sha256"]["protocol"] != PROTOCOL_SHA):
        raise ValueError("actual runtime manifest/protocol byte identity")
    for name, digest in manifest["files_sha256"].items():
        if sha(ROOT / name) != digest or result["source_sha256"].get(name) != digest:
            raise ValueError("source identity mismatch: " + name)
    if result["progress_file_sha256"] != sha(args.progress):
        raise ValueError("official progress byte identity")
    progress = [json.loads(line) for line in args.progress.read_text().splitlines()]
    audit = Auditor()
    model = SharedSmoothFlow(protocol)
    train, heldout = protocol["panels"]["train"], protocol["panels"]["heldout"]
    teacher = {name: model.evaluate(protocol["teacher_theta"], panel)["observed"]
               for name, panel in (("train", train), ("heldout", heldout))}
    teacher_hash = {name: hashlib.sha256(value.tobytes()).hexdigest() for name, value in teacher.items()}
    initial_u = normalized_from_theta(protocol["student_initial_theta"])
    lower, upper = np.asarray(protocol["parameter_lower"]), np.asarray(protocol["parameter_upper"])
    cache = {}
    def replay(parameters):
        key = tuple(np.asarray(parameters, dtype=np.float64).tolist())
        if key not in cache:
            cache[key] = model.evaluate(theta_from_normalized(parameters), train, teacher["train"], "forward")
        return cache[key]
    baseline = replay(initial_u)
    baseline_heldout = model.evaluate(theta_from_normalized(initial_u), heldout, teacher["heldout"])
    method_rows, all_qp_bounds = [], []
    adam_updates, gn_trials, rejected = 0, 0, 0
    for run in result["runs"]:
        method, parameters = run["method"], initial_u.copy()
        current = replay(parameters)
        audit.close("baseline_train_mse", current["mse"], run["baseline"]["train"]["normalized_mse"], 1e-12)
        audit.close("baseline_heldout_mse", baseline_heldout["mse"], run["baseline"]["heldout"]["normalized_mse"], 1e-12)
        for direction in ("forward", "adjoint"):
            audit.close("initial_" + direction + "_gradient", current["forward_gradient"], run["initial_gradient_check"][direction], 1e-10)
        audit.close("initial_singular_values", np.linalg.svd(current["jacobian"], compute_uv=False),
                    run["normalized_residual_jacobian_singular_values"]["initial"], 1e-10)
        first_gate_iteration, candidate_count = None, 0
        previous_elapsed = 0.
        if method == "adjoint_adam":
            spec = protocol["adjoint_adam"]
            moment, variance = np.zeros(4), np.zeros(4)
            beta1, beta2 = spec["betas"]
        elif method == "box_gn":
            spec = protocol["box_gn"]
            damping, radius = spec["initial_damping"], spec["initial_radius"]
        else:
            raise ValueError("unknown retained method")
        for iteration, record in enumerate(run["history"], start=1):
            if record["iteration"] != iteration or first_gate_iteration is not None:
                raise ValueError("nonsequential updates or failure to stop at first common gate")
            audit.close("pre_update_loss", current["mse"], record["pre_update_train_mse"], 1e-12)
            if method == "adjoint_adam":
                gradient = current["forward_gradient"]
                audit.close("adam_reverse_vs_replayed_forward_gradient", gradient, record["adjoint_gradient"], 1e-10)
                # Reconstruct moment arithmetic using the archived gradient;
                # its agreement with an independent direction is checked above.
                retained_gradient = np.asarray(record["adjoint_gradient"])
                moment = beta1 * moment + (1 - beta1) * retained_gradient
                variance = beta2 * variance + (1 - beta2) * retained_gradient**2
                rate = spec["learning_rate"] if iteration <= 80 else spec["learning_rate_after_update80"]
                direction = -rate * (moment / (1 - beta1**iteration)) / (
                    np.sqrt(variance / (1 - beta2**iteration)) + spec["epsilon"])
                candidate = np.clip(parameters + direction, lower, upper)
                audit.close("adam_first_moment", moment, record["first_moment"], 1e-14)
                audit.close("adam_second_moment", variance, record["second_moment"], 1e-14)
                audit.close("adam_learning_rate", rate, record["learning_rate"], 0.)
                audit.close("adam_step", candidate - parameters, record["normalized_step"], 2e-14)
                if record["candidate_evaluations_with_adjoint"] != 1:
                    raise ValueError("Adam candidate count")
                parameters = np.asarray(record["post_update_normalized_parameters"])
                audit.close("adam_post_parameters", candidate, parameters, 2e-14)
                current = replay(parameters)
                candidate_count += 1
                adam_updates += 1
            else:
                residual, jacobian = current["residual"], current["jacobian"]
                normal, gradient = jacobian.T @ jacobian, jacobian.T @ residual
                diagonal = np.maximum(np.diag(normal), spec["normal_diagonal_floor"])
                projected_norm = float(np.max(np.abs(parameters - np.clip(parameters - gradient, lower, upper))))
                audit.close("gn_projected_half_gradient", projected_norm, record["projected_half_gradient_infinity"], 1e-10)
                audit.close("gn_damping_before", damping, record["damping_before"], 0.)
                audit.close("gn_radius_before", radius, record["radius_before"], 0.)
                accepted = False
                candidates_this_iteration = 0
                if len(record["trials"]) > spec["maximum_attempts_per_iteration"]:
                    raise ValueError("GN candidate budget")
                if bool(record["stationary_noop"]) != (projected_norm <= spec["projected_half_gradient_noop_tolerance"]):
                    raise ValueError("GN stationary/noop decision")
                for attempt, trial in enumerate(record["trials"], start=1):
                    if accepted or trial["attempt"] != attempt:
                        raise ValueError("GN tried again after accepting")
                    audit.close("trial_damping", damping, trial["damping"], 0.)
                    audit.close("trial_radius", radius, trial["radius"], 0.)
                    lo, hi = np.maximum(lower - parameters, -radius), np.minimum(upper - parameters, radius)
                    delta = np.asarray(trial["normalized_step"])
                    feasible = np.clip(delta, lo, hi)
                    audit.close("finite_add_subtract_step_feasibility_roundoff", feasible, delta, 1e-12)
                    qp_matrix = normal + damping * np.diag(diagonal)
                    bound = tangent_bounds(qp_matrix, gradient, feasible, lo, hi)
                    if bound["global_objective_gap_upper"]["display_only"] > 1e-10:
                        raise ValueError("independent exact global QP gap")
                    all_qp_bounds.append({"iteration": iteration, "attempt": attempt,
                                          "global_objective_gap_upper": bound["global_objective_gap_upper"]})
                    audit.close("qp_objective", gradient @ feasible + .5 * feasible @ qp_matrix @ feasible,
                                trial["qp"]["objective"], 1e-11)
                    if trial["qp"]["faces_enumerated"] != 81:
                        raise ValueError("four-dimensional face count")
                    candidate = np.clip(parameters + delta, lower, upper)
                    audit.close("gn_candidate_theta", theta_from_normalized(candidate), trial["theta"], 1e-12)
                    prediction = float(-2 * gradient @ delta - delta @ normal @ delta)
                    audit.close("gn_prediction", prediction, trial["predicted_mse_decrease"], 1e-11)
                    ratio = None
                    evaluated = bool(np.isfinite(prediction) and prediction > 0)
                    if evaluated != trial["candidate_evaluated_with_derivatives"]:
                        raise ValueError("GN candidate evaluation condition")
                    if evaluated:
                        candidate_result = replay(candidate)
                        actual = current["mse"] - candidate_result["mse"]
                        ratio = actual / prediction
                        audit.close("gn_trial_loss", candidate_result["mse"], trial["train_mse"], 1e-12)
                        audit.close("gn_actual_decrease", actual, trial["actual_mse_decrease"], 1e-11)
                        audit.close("gn_actual_over_predicted", ratio, trial["actual_over_predicted"], 1e-7)
                        accepted = bool(np.isfinite(ratio) and ratio >= spec["acceptance_ratio_min"])
                        candidate_count += 1
                        candidates_this_iteration += 1
                        rejected += int(not accepted)
                    if accepted != trial["accepted"]:
                        raise ValueError("GN acceptance decision")
                    old_radius = radius
                    if ratio is None or ratio < spec["poor_ratio"]:
                        radius = max(spec["minimum_radius"], radius * spec["poor_radius_factor"])
                        damping = min(spec["maximum_damping"], damping * spec["poor_damping_factor"])
                    elif ratio > spec["good_ratio"]:
                        damping = max(spec["minimum_damping"], damping * spec["good_damping_factor"])
                        if np.max(np.abs(delta)) >= spec["trust_boundary_fraction"] * old_radius:
                            radius = min(spec["maximum_radius"], old_radius * spec["good_boundary_radius_factor"])
                    audit.close("trial_radius_after", radius, trial["radius_after"], 0.)
                    audit.close("trial_damping_after", damping, trial["damping_after"], 0.)
                    gn_trials += 1
                    if accepted:
                        parameters, current = candidate, candidate_result
                if candidates_this_iteration != record["candidate_evaluations_including_derivatives"]:
                    raise ValueError("GN candidate count")
                if bool(record["accepted_update"]) != accepted or bool(record["retained_original_parameters"]) == accepted:
                    raise ValueError("GN retained/accepted state")
                audit.close("gn_post_parameters", parameters, record["post_update_normalized_parameters"], 2e-13)
                # Use the exact retained float coordinates for later replays.
                parameters = np.asarray(record["post_update_normalized_parameters"])
                current = replay(parameters)
                audit.close("gn_damping_after", damping, record["damping_after"], 0.)
                audit.close("gn_radius_after", radius, record["radius_after"], 0.)
            audit.close("post_update_theta", theta_from_normalized(parameters), record["post_update_theta"], 1e-12)
            audit.close("post_update_loss", current["mse"], record["post_update_train_mse"], 1e-12)
            qualified = gate(current["mse"], baseline["mse"], protocol["common_train_gate"])
            if bool(record["train_gate_pass"]) != qualified:
                raise ValueError("training quality-gate decision")
            if qualified:
                first_gate_iteration = iteration
            if record["elapsed_seconds"] < previous_elapsed or record["iteration_seconds"] < 0:
                raise ValueError("monotone nonnegative retained timings required")
            previous_elapsed = record["elapsed_seconds"]
        retained_first = None if run["first_train_gate"] is None else run["first_train_gate"]["iteration"]
        if first_gate_iteration != retained_first or len(run["history"]) != run["iterations_completed"]:
            raise ValueError("first quality-gate or completed-update count")
        final_heldout = model.evaluate(theta_from_normalized(parameters), heldout, teacher["heldout"])
        audit.close("final_theta", theta_from_normalized(parameters), run["student_final_theta"], 1e-12)
        audit.close("final_train_mse", current["mse"], run["final"]["train"]["normalized_mse"], 1e-12)
        audit.close("final_heldout_mse", final_heldout["mse"], run["final"]["heldout"]["normalized_mse"], 1e-12)
        for direction in ("forward", "adjoint"):
            audit.close("final_" + direction + "_gradient", current["forward_gradient"], run["final_gradient_check"][direction], 1e-10)
        audit.close("final_singular_values", np.linalg.svd(current["jacobian"], compute_uv=False),
                    run["normalized_residual_jacobian_singular_values"]["final"], 1e-10)
        counts = run["total_counts"]
        derivative_steps, primal_steps = 128 * (candidate_count + 2), 512
        expected = {"actual_ssprk3_derivative_steps": derivative_steps, "actual_ssprk3_primal_steps": primal_steps,
                    "local_derivative_calls": 3 * derivative_steps,
                    "actual_integrator_stage_state_vectors_checked": 6 * (derivative_steps + primal_steps),
                    "inverse_evaluations": 2 * (6 * derivative_steps + 3 * primal_steps),
                    "initial_state_checks": 4 * (candidate_count + 6), "panel_evaluations": candidate_count + 6}
        expected["newton_iterations"] = 6 * expected["inverse_evaluations"]
        if any(counts[key] != value for key, value in expected.items()):
            raise ValueError("complete mathematical operation accounting")
        actual_gate = (gate(current["mse"], baseline["mse"], protocol["common_train_gate"])
                       and gate(final_heldout["mse"], baseline_heldout["mse"], protocol["heldout_gate"]))
        timings = run["timings_seconds"]
        component_sum = sum(value for key, value in timings.items() if key != "fresh_start_to_heldout_validated_result")
        if component_sum > timings["fresh_start_to_heldout_validated_result"] + 1e-8:
            raise ValueError("component timings exceed full method window")
        method_rows.append({"method": method, "actual_common_quality": actual_gate,
                            "replayed_candidate_count": candidate_count,
                            "replayed_final_train_mse": current["mse"],
                            "replayed_final_heldout_mse": final_heldout["mse"],
                            "first_common_train_gate_iteration": first_gate_iteration,
                            "recorded_complete_seconds": timings["fresh_start_to_heldout_validated_result"],
                            "recorded_component_seconds_sum": component_sum,
                            "complete_counts_recomputed": expected,
                            "local_teacher_byte_hashes_match_official": teacher_hash == run["teacher_observation_sha256"]})
    summary = result["summary"]
    if len(result["runs"]) == 2:
        left, right = result["runs"]
        if left["teacher_observation_sha256"] != right["teacher_observation_sha256"] or left["baseline"] != right["baseline"]:
            raise ValueError("official pair did not use identical teacher outputs and baselines")
        if summary.get("qualified_single_cost_comparison"):
            ratio = (left["timings_seconds"]["fresh_start_to_heldout_validated_result"] /
                     right["timings_seconds"]["fresh_start_to_heldout_validated_result"])
            audit.close("single_pair_cost_ratio", ratio, summary["single_execution_adam_over_box_complete_cost_ratio"], 1e-14)
    completed_events = [row["content"] for row in progress if row["event"] == "completed_method_run"]
    if len(completed_events) != len(result["runs"]):
        raise ValueError("retained progress/run count")
    for event, run in zip(completed_events, result["runs"], strict=True):
        if event != {key: value for key, value in run.items() if key != "history"}:
            raise ValueError("final JSON/progress method identity")
    return {"schema": "hcsn-smooth-identification-independent-review-v1", "pass": True,
            "review_source_sha256": sha(__file__), "official_result_sha256": sha(args.result),
            "official_progress_sha256": sha(args.progress), "protocol_sha256": PROTOCOL_SHA,
            "source_manifest_sha256": MANIFEST_SHA, "runtime_manifest_sha256": runtime_manifest_sha,
            "comparison_maximum_absolute_errors": audit.maximum,
            "comparison_counts": audit.comparisons, "methods": method_rows,
            "adam_updates_replayed": adam_updates, "gn_trials_replayed": gn_trials,
            "gn_evaluated_rejections_replayed": rejected, "independent_qp_global_bounds": all_qp_bounds,
            "local_replayed_teacher_byte_hashes": teacher_hash, "cached_unique_training_replays": len(cache),
            "local_replay_seconds_not_training_comparison": time.perf_counter() - started,
            "scope": "Read-only source/trace and numerical replay. No optimizer was rerun and no parameters selected. Forward sensitivities independently check recorded reverse gradients; exact rational tangent bounds independently check every four-dimensional QP. Local replay time is not historical training time; one pair does not establish a stable speed advantage."}


def main():
    parser = argparse.ArgumentParser()
    for name in ("result", "progress", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--expected-result-sha", required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("fresh independent review output required")
    try:
        result = verify(args)
    except Exception as error:
        result = {"schema": "hcsn-smooth-identification-independent-review-v1", "pass": False,
                  "error_type": type(error).__name__, "error": str(error), "traceback": traceback.format_exc(),
                  "review_source_sha256": sha(__file__)}
    with args.output.open("x") as stream:
        stream.write(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: result.get(key) for key in ("pass", "methods", "adam_updates_replayed", "gn_trials_replayed", "error")}, allow_nan=False))
    if not result["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
