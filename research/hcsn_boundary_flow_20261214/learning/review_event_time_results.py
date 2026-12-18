"""Read-only independent arithmetic audit of archived first-event training.

No neural module is imported and no teacher, candidate, or heldout is rerun.
Endpoint times, finite differences, losses, projected Armijo updates, event
segments, work counters and all artifact identities are reconstructed.
"""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("fresh independent event audit output required")
    protocol_path = ROOT/"learning/event_time_protocol_v1.json"
    protocol = json.loads(protocol_path.read_text())
    summary = json.loads((args.input_dir/"summary.json").read_text())
    completed = json.loads((args.input_dir/"payload_completed.json").read_text())
    manifest = json.loads((args.input_dir/"payload_manifest.json").read_text())
    identities = {}
    for name, expected in manifest["files_sha256"].items():
        if sha(ROOT/name) != expected:
            raise ValueError("frozen input identity mismatch: "+name)
    for name, identity in completed["outputs"].items():
        path = args.input_dir/name.removeprefix("results/")
        if not path.exists() and name.endswith(".zip"):
            continue
        if sha(path) != identity["sha256"] or path.stat().st_size != identity["bytes"]:
            raise ValueError("payload output identity mismatch: "+name)
        identities[str(path.name)] = identity["sha256"]
    for name, expected in summary["output_files_sha256"].items():
        if sha(args.input_dir/name) != expected:
            raise ValueError("summary member identity mismatch: "+name)
    if summary["protocol_sha256"] != sha(protocol_path):
        raise ValueError("study protocol identity mismatch")
    records = {}
    def collect(value):
        if isinstance(value, dict):
            if all(key in value for key in ("call", "event_found", "actual_steps", "gain", "drive")):
                if value["call"] in records and records[value["call"]] != value:
                    raise ValueError("one rollout has conflicting archived records")
                records[value["call"]] = value
            for item in value.values():
                collect(item)
        elif isinstance(value, list):
            for item in value:
                collect(item)
    collect(summary)
    errors = {name: 0. for name in
              ("endpoint_time", "endpoint_coefficients", "readout_coefficient_sum",
               "stored_fd_derivative", "stored_fd_error", "loss", "rmse", "loss_gradient",
               "candidate_gain", "armijo_threshold", "history_continuity",
               "continuous_error_recomputation")}
    dt = protocol["dt"]
    for event in records.values():
        if not event["event_found"]:
            continue
        left, right = event["left_state"][0], event["right_state"][0]
        if not (left > 0 > right and event["right_step"] == event["left_step"]+1):
            raise ValueError("strict first-event endpoint contract")
        gap = left-right
        time_value = dt*event["left_step"]+dt*left/gap
        errors["endpoint_time"] = max(errors["endpoint_time"], abs(time_value-event["event_time"]))
        if event["derivative_program"]:
            beta = np.array([-dt*right/gap**2, dt*left/gap**2])
            errors["endpoint_coefficients"] = max(errors["endpoint_coefficients"],
                float(np.max(np.abs(beta-event["endpoint_time_coefficients"]))))
            errors["readout_coefficient_sum"] = max(errors["readout_coefficient_sum"], abs(float(beta.sum())-dt/gap))
        if (event["qualified"] and
            max(event["actual_left_interpolated_right_margin_velocities"]+[event["segment_margin_velocity"]])
                > -protocol["minimum_downward_speed"]):
            raise ValueError("qualified event violates declared velocity check")
    gradient_rows = summary["training_event_derivative_checks"]+summary["heldout_event_derivative_checks_after_training"]
    fd_max = 0.
    for check in gradient_rows:
        nominal, perturbed = check["center"], check["perturbations"]
        if not all(row["left_step"] == nominal["left_step"] for row in perturbed):
            raise ValueError("finite-difference event segment changed")
        times = np.array([row["event_time"] for row in perturbed])
        derivative = float(np.dot([1., -8., 8., -1.], times)/(12*protocol["gradient_check"]["step"]))
        difference = abs(derivative-nominal["event_gain_gradient_adjoint"])
        fd_max = max(fd_max, difference)
        errors["stored_fd_derivative"] = max(errors["stored_fd_derivative"], abs(derivative-check["fourth_order_derivative"]))
        errors["stored_fd_error"] = max(errors["stored_fd_error"], abs(difference-check["absolute_error"]))
    targets = [event["event_time"] for event in summary["discrete"]["training_targets"]]
    heldout_targets = [event["event_time"] for event in summary["discrete"]["heldout_targets"]]
    def check_objective(objective, target):
        if not objective["valid"]:
            return
        residual = np.array([event["event_time"] for event in objective["events"]])-target
        loss, rmse = float(np.mean(residual**2)/2), float(np.sqrt(np.mean(residual**2)))
        errors["loss"] = max(errors["loss"], abs(loss-objective["loss"]))
        errors["rmse"] = max(errors["rmse"], abs(rmse-objective["rmse"]))
        if "gradient" in objective:
            slopes = [event["event_gain_gradient_adjoint"] for event in objective["events"]]
            gradient = float(np.dot(residual, slopes)/len(residual))
            errors["loss_gradient"] = max(errors["loss_gradient"], abs(gradient-objective["gradient"]))
    current_gain = protocol["initial_gain"]
    current = summary["discrete"]["initial_training"]
    check_objective(current, targets)
    accepted, rejected, no_event, crossed, crossed_accepted = 0, 0, 0, 0, 0
    spec = protocol["optimizer"]
    for number, iteration in enumerate(summary["training"]["history"], start=1):
        if iteration["iteration"] != number:
            raise ValueError("missing training iteration")
        errors["history_continuity"] = max(errors["history_continuity"], abs(iteration["gain_before"]-current_gain),
                                           abs(iteration["loss_before"]-current["loss"]))
        if abs(iteration["adjoint_loss_gradient"]-current["gradient"]) > 1e-14:
            raise ValueError("optimizer did not use archived actual adjoint gradient")
        for trial_number, trial in enumerate(iteration["trials"], start=1):
            step = spec["initial_step"]*spec["shrink"]**(trial_number-1)
            candidate = float(np.clip(current_gain-step*current["gradient"], *spec["gain_box"]))
            errors["candidate_gain"] = max(errors["candidate_gain"], abs(candidate-trial["candidate_gain"]))
            proposed = trial.get("objective")
            if proposed is None:
                if trial["accepted"]:
                    raise ValueError("accepted trial has no actual objective")
                rejected += 1
                continue
            check_objective(proposed, targets)
            threshold = current["loss"]+spec["armijo"]*current["gradient"]*(candidate-current_gain)
            errors["armijo_threshold"] = max(errors["armijo_threshold"], abs(threshold-trial["armijo_upper_loss"]))
            decision = proposed["valid"] and proposed["loss"] <= threshold
            if bool(decision) != trial["accepted"]:
                raise ValueError("Armijo decision mismatch")
            changed = any(a.get("left_step") != b.get("left_step") for a,b in zip(proposed["events"], current["events"]))
            crossed += int(changed)
            no_event += sum(not event["event_found"] for event in proposed["events"])
            if trial["accepted"]:
                accepted += 1
                crossed_accepted += int(changed)
                if trial_number != len(iteration["trials"]):
                    raise ValueError("trials continued after an accepted step")
            else:
                rejected += 1
        current_gain, current = iteration["gain_after"], iteration["objective_after"]
        check_objective(current, targets)
    check_objective(summary["discrete"]["initial_heldout"], heldout_targets)
    check_objective(summary["discrete"]["final_heldout"], heldout_targets)
    for row in summary["continuous"]:
        reference_error = abs(row["ordinary"]["event_time"]-row["refined"]["event_time"])
        key = "training_targets" if row["input_index"] < 2 else "heldout_targets"
        local_index = row["input_index"] % 2
        if row["parameter_policy"] == "teacher":
            discrete_time = summary["discrete"][key][local_index]["event_time"]
        else:
            key = "final_training" if row["input_index"] < 2 else "final_heldout"
            discrete_time = summary["discrete"][key]["events"][local_index]["event_time"]
        integration_error = abs(discrete_time-row["refined"]["event_time"])
        errors["continuous_error_recomputation"] = max(errors["continuous_error_recomputation"],
            abs(reference_error-row["reference_refinement_error"]),
            abs(integration_error-row["discrete_interpolation_vs_continuous_error"]))
    counts = summary["counters_final"]
    derivative_steps = sum(event["actual_steps"] for event in records.values() if event["derivative_program"])
    primal_steps = sum(event["actual_steps"] for event in records.values() if not event["derivative_program"])
    inverse = sum(event["actual_inverse_evaluations"] for event in records.values())+counts["continuous_rhs_calls"]
    progress = [json.loads(line) for line in (args.input_dir/"progress.jsonl").read_text().splitlines()]
    last_training = max(i for i,row in enumerate(progress) if row["event"] == "training_iteration")
    first_heldout = min(i for i,row in enumerate(progress) if row["event"] == "heldout_event_gradient_check_after_training")
    first_continuous = min(i for i,row in enumerate(progress) if row["event"] == "continuous_reference_after_training")
    checks = {
        "all_recorded_arithmetic_within_1e_minus9": max(errors.values()) <= 1e-9,
        "independent_recomputed_event_fd_within_frozen_budget": fd_max <= protocol["gradient_check"]["event_gradient_absolute_tolerance"],
        "all_rollout_records_present": sorted(records) == list(range(1, counts["discrete_rollouts"]+1)),
        "actual_derivative_step_accounting": derivative_steps == counts["actual_derivative_steps"],
        "actual_primal_step_accounting": primal_steps == counts["actual_primal_steps"],
        "all_six_internal_nodes_accounted": 6*(derivative_steps+primal_steps) == counts["actual_internal_stage_vectors_checked"],
        "actual_inverse_call_accounting": inverse == counts["actual_inverse_evaluations"],
        "all_16_iterations_present": len(summary["training"]["history"]) == 16,
        "heldout_diagnostics_after_fixed_training": first_heldout > last_training,
        "continuous_reference_after_training": first_continuous > first_heldout,
        "official_scientific_checks_all_pass": summary["all_pass"] and all(summary["checks"].values())}
    result = {"schema": "hcsn-first-event-independent-record-review-v1",
              "source_sha256": sha(__file__), "protocol_sha256": sha(protocol_path),
              "official_summary_sha256": sha(args.input_dir/"summary.json"),
              "verified_artifact_count": len(identities), "verified_artifacts": identities,
              "recomputation_errors": errors, "recomputed_maximum_event_fd_error": fd_max,
              "unique_rollout_records": len(records), "accepted_trials": accepted,
              "rejected_trials": rejected, "actual_no_event_candidate_trajectories": no_event,
              "trials_crossing_event_segments": crossed, "accepted_trials_crossing_event_segments": crossed_accepted,
              "counts_recomputed": {"derivative_steps": derivative_steps, "primal_steps": primal_steps,
                                   "inverse_evaluations": inverse},
              "checks": checks, "all_pass": bool(all(checks.values())),
              "neural_trajectories_rerun": False,
              "scope": "Independent reconstruction from original endpoints and all fixed trials; static endpoint-adjoint proof and archived primal finite differences, not a new continuous-gradient or interval-first-event proof."}
    with args.output.open("x") as stream:
        stream.write(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({key: result[key] for key in
                      ("all_pass", "recomputation_errors", "unique_rollout_records", "accepted_trials",
                       "rejected_trials", "trials_crossing_event_segments", "accepted_trials_crossing_event_segments", "checks")}, indent=2))
    if not result["all_pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
