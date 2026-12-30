"""Independently replay a completed fixed128 BP repair without optimizing.

Every archived reverse gradient is compared to forward sensitivity. Moment,
projection and loss arithmetic are reconstructed. New heldout and historical
failure identities are kept separate; no checkpoint is selected by this code.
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

from review_smooth_identification import Auditor
from smooth_learning_core import SharedSmoothFlow, normalized_from_theta, theta_from_normalized

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PROTOCOL_SHA = "740305cceaf4a489ae34eae932293f612f8ca33001fd4c8acdc4eca2386d1c24"
SOURCE_MANIFEST_SHA = "0d45ffca4c46ec12815a5f05429fa2afe3cde50a98d2b4668f664670194d1e85"
RUNTIME_MANIFEST_SHA = "4155bd724e06f36d202ad5f5e6816c876c0e278ad0cb426bbc8f6cb14ca455b1"
PRIOR_SHA = "a9fac02ff8aa8cbc41f0123072e95b8b51367bc0b64274341b7195fff751b83e"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def gate(loss, baseline, spec):
    return bool(loss <= spec["normalized_mse_max"] and loss <= baseline * spec["fraction_of_initial_mse_max"])


def verify(args):
    began = time.perf_counter()
    protocol_path, manifest_path = HERE / "smooth_adam_repair_protocol_v1.json", HERE / "smooth_adam_repair_payload_manifest_v1.json"
    prior_path = ROOT / "results/smooth_identification.cpu.v1.json"
    if (sha(protocol_path) != PROTOCOL_SHA or sha(manifest_path) != SOURCE_MANIFEST_SHA
            or sha(prior_path) != PRIOR_SHA or sha(args.result) != args.expected_result_sha):
        raise ValueError("immutable input identity")
    protocol, manifest, result, prior = [json.loads(path.read_text()) for path in
                                         (protocol_path, manifest_path, args.result, prior_path)]
    if (result["protocol_sha256"] != PROTOCOL_SHA or result["manifest_sha256"] != RUNTIME_MANIFEST_SHA
            or result["prior_failed_result_sha256"] != PRIOR_SHA
            or result["progress_file_sha256"] != sha(args.progress)):
        raise ValueError("runtime identity chain")
    for name, digest in manifest["files_sha256"].items():
        if sha(ROOT / name) != digest or result["source_sha256"].get(name) != digest:
            raise ValueError("frozen source mismatch: " + name)
    audit = Auditor()
    model = SharedSmoothFlow(protocol)
    train, heldout = protocol["panels"]["train"], protocol["panels"]["heldout"]
    target = model.evaluate(protocol["teacher_theta"], train)["observed"]
    train_hash = hashlib.sha256(target.tobytes()).hexdigest()
    if train_hash != protocol["unchanged_train_teacher_sha256"] or train_hash != result["teacher_observation_sha256"]["train"]:
        raise ValueError("unchanged train teacher bytes")
    initial_u = normalized_from_theta(protocol["student_initial_theta"])
    u = initial_u.copy()
    current = model.evaluate(theta_from_normalized(u), train, target, "forward")
    baseline = current["mse"]
    audit.close("baseline_train", baseline, result["baseline"]["train"]["normalized_mse"], 1e-12)
    for direction in ("forward", "adjoint"):
        audit.close("initial_" + direction + "_gradient", current["forward_gradient"], result["initial_gradient"][direction], 1e-10)
    audit.close("initial_singular_values", np.linalg.svd(current["jacobian"], compute_uv=False),
                result["normalized_residual_jacobian_singular_values"]["initial"], 1e-10)
    lower, upper = np.asarray(protocol["parameter_lower"]), np.asarray(protocol["parameter_upper"])
    spec = protocol["adjoint_adam"]
    beta1, beta2 = spec["betas"]
    moment, variance = np.zeros(4), np.zeros(4)
    first_gate, prefix_equal, previous_elapsed = None, True, 0.
    met_at_updates = []
    for iteration, row in enumerate(result["history"], start=1):
        if row["iteration"] != iteration:
            raise ValueError("sequential fixed-update index")
        audit.close("pre_update_train_mse", current["mse"], row["pre_update_train_mse"], 1e-12)
        audit.close("reverse_vs_independent_forward_gradient", current["forward_gradient"], row["adjoint_gradient"], 1e-10)
        gradient = np.asarray(row["adjoint_gradient"])
        moment = beta1 * moment + (1 - beta1) * gradient
        variance = beta2 * variance + (1 - beta2) * gradient**2
        rate = spec["learning_rate"] if iteration <= 80 else spec["learning_rate_after_update80"]
        direction = -rate * (moment / (1 - beta1**iteration)) / (np.sqrt(variance / (1 - beta2**iteration)) + spec["epsilon"])
        candidate = np.clip(u + direction, lower, upper)
        audit.close("first_moment", moment, row["first_moment"], 1e-14)
        audit.close("second_moment", variance, row["second_moment"], 1e-14)
        audit.close("learning_rate", rate, row["learning_rate"], 0.)
        audit.close("actual_step", candidate - u, row["normalized_step"], 2e-14)
        audit.close("post_normalized_parameters", candidate, row["post_update_normalized_parameters"], 2e-14)
        if bool(np.any(candidate != u + direction)) != row["projection_active"] or row["candidate_evaluations_with_adjoint"] != 1:
            raise ValueError("projection or candidate count")
        u = np.asarray(row["post_update_normalized_parameters"])
        audit.close("post_theta", theta_from_normalized(u), row["post_update_theta"], 1e-12)
        current = model.evaluate(theta_from_normalized(u), train, target, "forward")
        audit.close("post_update_train_mse", current["mse"], row["post_update_train_mse"], 1e-12)
        met_gate = gate(current["mse"], baseline, protocol["common_train_gate"])
        if met_gate != row["train_gate_met_at_this_update"]:
            raise ValueError("diagnostic-only gate mismatch")
        if met_gate:
            met_at_updates.append(iteration)
            if first_gate is None:
                first_gate = iteration
        if iteration <= 6:
            original = prior["runs"][0]["history"][iteration - 1]
            for key in ("pre_update_train_mse", "post_update_train_mse", "learning_rate", "adjoint_gradient",
                        "first_moment", "second_moment", "normalized_step", "post_update_normalized_parameters", "post_update_theta"):
                prefix_equal = prefix_equal and row[key] == original[key]
        if row["elapsed_seconds"] < previous_elapsed or row["iteration_seconds"] < 0:
            raise ValueError("invalid retained timing order")
        previous_elapsed = row["elapsed_seconds"]
        if iteration % 16 == 0:
            print(json.dumps({"reviewed_fixed_updates": iteration, "optimizer_reexecuted": False}), flush=True)
    if (len(result["history"]) != 128 or result["iterations_completed"] != 128 or result["selected_update"] != 128
            or not prefix_equal or result["first_train_gate_diagnostic_only"]["iteration"] != first_gate
            or result["first_train_gate_diagnostic_only"]["used_for_stopping_or_model_selection"]):
        raise ValueError("fixed128/final-only selection or original prefix identity")
    audit.close("final_theta", theta_from_normalized(u), result["student_final_theta"], 1e-12)
    audit.close("final_train", current["mse"], result["final"]["train"]["normalized_mse"], 1e-12)
    for direction in ("forward", "adjoint"):
        audit.close("final_" + direction + "_gradient", current["forward_gradient"], result["final_gradient"][direction], 1e-10)
    audit.close("final_singular_values", np.linalg.svd(current["jacobian"], compute_uv=False),
                result["normalized_residual_jacobian_singular_values"]["final"], 1e-10)
    heldout_target = model.evaluate(protocol["teacher_theta"], heldout)["observed"]
    heldout_hash = hashlib.sha256(heldout_target.tobytes()).hexdigest()
    baseline_heldout = model.evaluate(theta_from_normalized(initial_u), heldout, heldout_target)
    final_heldout = model.evaluate(theta_from_normalized(u), heldout, heldout_target)
    audit.close("baseline_new_heldout", baseline_heldout["mse"], result["baseline"]["new_heldout"]["normalized_mse"], 1e-12)
    audit.close("final_new_heldout", final_heldout["mse"], result["final"]["new_heldout"]["normalized_mse"], 1e-12)
    scales = np.asarray(protocol["channel_scales"] * len(protocol["graph"]))
    for index, group in enumerate(result["new_heldout_group_diagnostics"]):
        part = slice(4 * index, 4 * index + 4)
        for label, observed in (("initial", baseline_heldout["observed"]), ("final", final_heldout["observed"])):
            mse = float(np.mean(((observed[:, part] - heldout_target[:, part]) / scales)**2))
            audit.close("heldout_group_" + label, mse, group[label]["normalized_mse"], 1e-12)
        if group["seed"] != heldout["seeds"][index] or group["used_for_selection_or_additional_gate"]:
            raise ValueError("new seed-group diagnostic policy")
    expected_counts = {"panel_evaluations": 134, "actual_ssprk3_derivative_steps": 16640,
                       "actual_ssprk3_primal_steps": 1280, "local_derivative_calls": 49920,
                       "actual_integrator_stage_state_vectors_checked": 107520,
                       "initial_state_checks": 560, "inverse_evaluations": 207360, "newton_iterations": 1244160}
    if any(result["total_counts"][key] != value for key, value in expected_counts.items()):
        raise ValueError("full fixed-budget derivative and heldout costs")
    progress = [json.loads(line) for line in args.progress.read_text().splitlines()]
    retained_updates = [row["content"] for row in progress if row["event"] == "fixed_adam_iteration"]
    if retained_updates != result["history"]:
        raise ValueError("original progress and final history mismatch")
    timings = result["timings_seconds"]
    component_sum = sum(value for key, value in timings.items() if key != "fresh_method_start_to_new_heldout_validated_result")
    if component_sum > timings["fresh_method_start_to_new_heldout_validated_result"] + 1e-8:
        raise ValueError("complete method timing composition")
    actual_quality = (gate(current["mse"], baseline, protocol["common_train_gate"])
                      and gate(final_heldout["mse"], baseline_heldout["mse"], protocol["heldout_gate"]))
    return {"schema": "hcsn-smooth-adam-repair-independent-review-v1", "pass": True,
            "scientific_common_quality_pass": actual_quality,
            "official_result_sha256": sha(args.result), "official_progress_sha256": sha(args.progress),
            "review_source_sha256": sha(__file__), "protocol_sha256": PROTOCOL_SHA,
            "source_manifest_sha256": SOURCE_MANIFEST_SHA, "runtime_manifest_sha256": RUNTIME_MANIFEST_SHA,
            "prior_failure_sha256_unchanged": sha(prior_path), "original_six_update_prefix_exactly_preserved": prefix_equal,
            "updates_replayed": 128, "first_train_gate_diagnostic_iteration": first_gate,
            "updates_meeting_train_gate": met_at_updates,
            "comparison_maximum_absolute_errors": audit.maximum, "comparison_counts": audit.comparisons,
            "teacher_byte_identity": {"train": train_hash == result["teacher_observation_sha256"]["train"],
                                      "new_heldout": heldout_hash == result["teacher_observation_sha256"]["new_heldout"]},
            "recomputed_full_counts": expected_counts, "recorded_method_seconds": timings["fresh_method_start_to_new_heldout_validated_result"],
            "recorded_component_seconds_sum": component_sum,
            "replayed_final_train_mse": current["mse"], "replayed_final_new_heldout_mse": final_heldout["mse"],
            "local_replay_seconds_not_training_comparison": time.perf_counter() - began,
            "scope": "Every fixed update/gradient/loss and final new-heldout observation replayed; no new optimization or checkpoint selection. Original failed run remains unchanged. This is a post-failure toy-system qualification, not a new fair optimizer speed comparison."}


def main():
    parser = argparse.ArgumentParser()
    for name in ("result", "progress", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--expected-result-sha", required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("fresh repair review output required")
    try:
        result = verify(args)
    except Exception as error:
        result = {"schema": "hcsn-smooth-adam-repair-independent-review-v1", "pass": False,
                  "error_type": type(error).__name__, "error": str(error), "traceback": traceback.format_exc(),
                  "review_source_sha256": sha(__file__)}
    with args.output.open("x") as stream:
        stream.write(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: result.get(key) for key in ("pass", "scientific_common_quality_pass", "updates_replayed", "error")}, allow_nan=False))
    if not result["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
