"""Read-only replay of frozen first-event observations and optimization records.

The event loop and forward sensitivity are separate from EventTask. This code
does not import the optimizer, run new optimization, or repeat continuous ODEs.
It uses the frozen actual SmoothNoisyFlow step, already independently checked.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_name] = "1"
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from smooth_receiver import SmoothNoisyFlow
from causal_network import base_module

PROTOCOL_SHA = "1e50152c2311cc4bd47c8ea68156142d95acfdcd8a7f0375a0cf03451e56af5c"
RESULT_SHA = "e912f03d21a2e0bc723ccab85abbeaf2a8bf9d1d6bc028527f1854bfcd932a72"
PROGRESS_SHA = "ddf9f2ab0a7211b3a59c40e4ee24c1d5fb89e8463aa6d25dc4622a9022ea6ff6"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Check:
    def __init__(self):
        self.maximum, self.counts = {}, {}

    def close(self, name, actual, expected, tolerance=1e-11):
        left, right = np.asarray(actual, dtype=float), np.asarray(expected, dtype=float)
        if left.shape != right.shape or not np.isfinite(left).all() or not np.isfinite(right).all():
            raise ValueError("finite matching arrays required: " + name)
        error = float(np.max(np.abs(left-right)))
        self.maximum[name] = max(self.maximum.get(name, 0.), error)
        self.counts[name] = self.counts.get(name, 0)+1
        if error > tolerance:
            raise ValueError(name + " disagreement: " + str(error))


def events_in(value, collected):
    if isinstance(value, dict):
        if all(key in value for key in ("call", "gain", "drive", "event_found", "actual_steps")):
            number = value["call"]
            if number in collected and collected[number] != value:
                raise ValueError("conflicting copies of a recorded event")
            collected[number] = value
        for child in value.values():
            events_in(child, collected)
    elif isinstance(value, list):
        for child in value:
            events_in(child, collected)


def replay_event(record, protocol, flow, physical, check):
    fixed = protocol["fixed_parameters"]
    theta = np.array([record["gain"], fixed["eta"], fixed["amplitude"], fixed["ratio"]])
    state = physical.copy()
    state[0] -= flow.base.boundary(state[2::4], theta[:3])[0]["b"][0]
    flow.validate(state, theta)
    dt, differentiated = protocol["dt"], record["derivative_program"]
    tangent = np.zeros(4)
    stage_hash = hashlib.sha256()
    inverse_before = flow.inverse_evaluations
    for index in range(protocol["maximum_steps"]):
        before, before_tangent = state.copy(), tangent.copy()
        state, local_a, local_b, stages = flow.step(state, theta, dt, drive=record["drive"], derivatives=differentiated)
        stage_hash.update(np.stack(stages).tobytes())
        if differentiated:
            tangent = local_a@tangent+local_b[:, 0]
        if before[0] > 0 and state[0] <= 0:
            gap, fraction = before[0]-state[0], before[0]/(before[0]-state[0])
            event_time = (index+fraction)*dt
            interpolated = before+fraction*(state-before)
            speeds = [float(flow.rhs(point, theta, record["drive"])[0]) for point in (before, interpolated, state)]
            slope = -gap/dt
            transverse = max(speeds+[slope]) <= -protocol["minimum_downward_speed"]
            interior = protocol["minimum_endpoint_fraction"] < fraction < 1-protocol["minimum_endpoint_fraction"]
            if (not record["event_found"] or index != record["left_step"] or index+1 != record["right_step"]
                    or index+1 != record["actual_steps"] or bool(transverse and interior) != record["qualified"]):
                raise ValueError("first discrete event segment or qualification changed")
            for name, actual, expected in (
                    ("left_state", before, record["left_state"]), ("right_state", state, record["right_state"]),
                    ("interpolated_state", interpolated, record["interpolated_state"]),
                    ("event_time", event_time, record["event_time"]), ("fraction", fraction, record["fraction"]),
                    ("segment_speed", slope, record["segment_margin_velocity"]),
                    ("actual_three_speeds", speeds, record["actual_left_interpolated_right_margin_velocities"])):
                check.close(name, actual, expected)
            if flow.inverse_evaluations-inverse_before != record["actual_inverse_evaluations"]:
                raise ValueError("every replayed inverse evaluation must be accounted")
            result = {"time": event_time, "gradient": None,
                      "stage_bytes_match": stage_hash.hexdigest() == record["actual_stage_sha256"]}
            if differentiated:
                coefficients = np.array([-dt*state[0]/gap**2, dt*before[0]/gap**2])
                gradient = float(coefficients@np.array([before_tangent[0], tangent[0]]))
                check.close("endpoint_injections", coefficients, record["endpoint_time_coefficients"], 1e-10)
                check.close("independent_forward_vs_recorded_adjoint", gradient, record["event_gain_gradient_adjoint"], 1e-10)
                check.close("independent_forward_vs_recorded_forward", gradient, record["event_gain_gradient_forward"], 1e-10)
                result["gradient"] = gradient
            return result
    if record["event_found"]:
        raise ValueError("recorded event disappeared during independent first-event loop")
    return {"time": None, "gradient": None, "stage_bytes_match": stage_hash.hexdigest() == record["actual_stage_sha256"]}


def objective(row, targets, replayed, check):
    if not row["valid"]:
        raise ValueError("this frozen run contains an invalid objective")
    events = row["events"]
    difference = np.array([replayed[event["call"]]["time"] for event in events])-targets
    loss, rmse = float(.5*np.mean(difference**2)), float(np.sqrt(np.mean(difference**2)))
    check.close("objective_loss", loss, row["loss"], 1e-12)
    check.close("objective_rmse", rmse, row["rmse"], 1e-11)
    check.close("objective_time_errors", difference, row["time_errors"], 1e-11)
    gradient = None
    if row.get("gradient") is not None:
        gradient = float(np.mean(difference*np.array([replayed[event["call"]]["gradient"] for event in events])))
        check.close("objective_gradient", gradient, row["gradient"], 1e-10)
    return loss, rmse, gradient


def verify(args):
    began = time.perf_counter()
    directory = args.result_dir
    summary_path, progress_path = directory/"summary.json", directory/"progress.jsonl"
    protocol_path = ROOT/"learning/event_time_protocol_v1.json"
    if (sha(summary_path) != RESULT_SHA or sha(progress_path) != PROGRESS_SHA or sha(protocol_path) != PROTOCOL_SHA):
        raise ValueError("frozen protocol/result/progress identity")
    protocol, result, manifest, completed = [json.loads(path.read_text()) for path in
        (protocol_path, summary_path, directory/"payload_manifest.json", directory/"payload_completed.json")]
    for path, digest in manifest["files_sha256"].items():
        if sha(ROOT/path) != digest:
            raise ValueError("frozen source mismatch: "+path)
    for name, digest in result["output_files_sha256"].items():
        if sha(directory/name) != digest:
            raise ValueError("retained artifact mismatch: "+name)
    for name, item in completed["outputs"].items():
        if name == "event_time_results_v1.zip":
            continue
        local = directory/Path(name).name
        if local.stat().st_size != item["bytes"] or sha(local) != item["sha256"]:
            raise ValueError("completed retained artifact mismatch: "+name)
    check = Check()
    events = {}
    events_in(result, events)
    if sorted(events) != list(range(1, 145)):
        raise ValueError("all 144 original discrete calls must be uniquely recoverable")
    flow = SmoothNoisyFlow(protocol["graph"], protocol["message_noise"])
    fixed, initial = protocol["fixed_parameters"], protocol["initial_state_policy"]
    theta0 = np.array([0., fixed["eta"], fixed["amplitude"], fixed["ratio"]])
    prepared = flow.base.boundary(np.array([initial["z"]]), theta0[:3])[0]
    risk = base_module.field.channels_numpy(prepared, np.array([initial["margin"]]))[0, 2]
    physical = np.array([initial["margin"]+prepared["b"][0], 1.62*risk, initial["z"], initial["w"]])
    check.close("physical_initial", physical, result["initial"]["physical_a_h_z_w"], 1e-14)
    replayed = {}
    for number, record in sorted(events.items()):
        if time.perf_counter()-began > 360:
            raise TimeoutError("bounded read-only event replay budget")
        replayed[number] = replay_event(record, protocol, flow, physical, check)
        if number % 16 == 0:
            print(json.dumps({"event_rollouts_replayed": number, "optimization_reexecuted": False}), flush=True)
    discrete = result["discrete"]
    targets = np.array([replayed[e["call"]]["time"] for e in discrete["training_targets"]])
    heldout_targets = np.array([replayed[e["call"]]["time"] for e in discrete["heldout_targets"]])
    current = objective(discrete["initial_training"], targets, replayed, check)
    initial_loss = current[0]
    gain, spec, trial_count, accepted_count = protocol["initial_gain"], protocol["optimizer"], 0, 0
    for iteration, row in enumerate(result["training"]["history"], start=1):
        if row["iteration"] != iteration or row["stationary_noop"]:
            raise ValueError("unexpected frozen iteration or stationary policy")
        check.close("gain_before", gain, row["gain_before"], 1e-14)
        check.close("loss_before", current[0], row["loss_before"], 1e-12)
        check.close("loss_gradient_before", current[2], row["adjoint_loss_gradient"], 1e-10)
        gradient = row["adjoint_loss_gradient"]
        projected = abs(gain-float(np.clip(gain-gradient, *spec["gain_box"])))
        check.close("projected_gradient", projected, row["projected_gradient_norm"], 1e-14)
        accepted = False
        for attempt, trial in enumerate(row["trials"], start=1):
            trial_count += 1
            step = spec["initial_step"]*spec["shrink"]**(attempt-1)
            candidate = float(np.clip(gain-step*gradient, *spec["gain_box"]))
            displacement = candidate-gain
            check.close("candidate_step_size", step, trial["step_size"], 0.)
            check.close("candidate_gain", candidate, trial["candidate_gain"], 1e-14)
            check.close("candidate_displacement", displacement, trial["actual_projected_displacement"], 1e-14)
            proposed = objective(trial["objective"], targets, replayed, check)
            armijo = current[0]+spec["armijo"]*gradient*displacement
            check.close("armijo_threshold", armijo, trial["armijo_upper_loss"], 1e-12)
            if displacement*gradient >= 0 or bool(proposed[0] <= armijo) != trial["accepted"]:
                raise ValueError("recorded Armijo decision is inconsistent")
            if trial["accepted"]:
                if attempt != len(row["trials"]):
                    raise ValueError("evaluations after accepted candidate")
                accepted, gain = True, candidate
                accepted_count += 1
        if accepted != row["accepted"]:
            raise ValueError("outer acceptance mismatch")
        current = objective(row["objective_after"], targets, replayed, check)
        check.close("gain_after", gain, row["gain_after"], 1e-14)
        check.close("loss_after", current[0], row["loss_after"], 1e-12)
    if len(result["training"]["history"]) != 16 or trial_count != 32 or accepted_count != 16:
        raise ValueError("fixed event study update/candidate counts")
    final_train = objective(discrete["final_training"], targets, replayed, check)
    initial_heldout = objective(discrete["initial_heldout"], heldout_targets, replayed, check)
    final_heldout = objective(discrete["final_heldout"], heldout_targets, replayed, check)
    for label, value in (("final_training_rmse", final_train[1]), ("initial_heldout_rmse", initial_heldout[1]),
                         ("final_heldout_rmse", final_heldout[1]), ("final_gain", gain),
                         ("gain_absolute_error", abs(gain-protocol["teacher_gain"])),
                         ("training_loss_fraction", final_train[0]/initial_loss)):
        check.close(label, value, result[label], 1e-11)
    for row in result["training_event_derivative_checks"]+result["heldout_event_derivative_checks_after_training"]:
        times = [replayed[e["call"]]["time"] for e in row["perturbations"]]
        derivative = (times[0]-8*times[1]+8*times[2]-times[3])/(12*protocol["gradient_check"]["step"])
        check.close("fourth_order_event_difference", derivative, row["fourth_order_derivative"], 1e-8)
        check.close("fourth_order_event_error", abs(derivative-replayed[row["center"]["call"]]["gradient"]), row["absolute_error"], 1e-8)
        if not all(e["left_step"] == row["center"]["left_step"] for e in row["perturbations"]):
            raise ValueError("finite differences crossed event segments")
    initial_checks = [row for row in result["training_event_derivative_checks"] if row["gain"] == protocol["initial_gain"]]
    loss_points = []
    for index in range(4):
        values = np.array([replayed[row["perturbations"][index]["call"]]["time"] for row in initial_checks])
        loss_points.append(float(.5*np.mean((values-targets)**2)))
    loss_fd = (loss_points[0]-8*loss_points[1]+8*loss_points[2]-loss_points[3])/(12*protocol["gradient_check"]["step"])
    initial_gradient = objective(discrete["initial_training"], targets, replayed, check)[2]
    check.close("initial_loss_fd_error", abs(loss_fd-initial_gradient), result["initial_loss_gradient_error"], 1e-8)
    progress = [json.loads(line) for line in progress_path.read_text().splitlines()]
    if [row["content"] for row in progress if row["event"] == "training_iteration"] != result["training"]["history"]:
        raise ValueError("retained progress is not the final optimization history")
    cutoff = result["counters_after_training"]["discrete_rollouts"]
    if any(events[n]["drive"] not in protocol["training_drives"] for n in range(1, cutoff+1)):
        raise ValueError("heldout used during optimization")
    derivative_steps = sum(e["actual_steps"] for e in events.values() if e["derivative_program"])
    primal_steps = sum(e["actual_steps"] for e in events.values() if not e["derivative_program"])
    expected = {"discrete_rollouts": 144, "actual_derivative_steps": derivative_steps,
                "actual_primal_steps": primal_steps, "actual_internal_stage_vectors_checked": 6*(derivative_steps+primal_steps),
                "actual_inverse_evaluations": 6*derivative_steps+3*primal_steps+3*len(events)}
    for key, value in expected.items():
        if result["counters_before_continuous_reference"][key] != value:
            raise ValueError("full discrete cost accounting: "+key)
    if result["counters_before_continuous_reference"]["actual_newton_iterations"] != 6*expected["actual_inverse_evaluations"]:
        raise ValueError("discrete Newton iteration accounting")
    continuous_max, refinement_max = 0., 0.
    for row in result["continuous"]:
        ref = abs(row["ordinary"]["event_time"]-row["refined"]["event_time"])
        pool = discrete["training_targets"]+discrete["heldout_targets"] if row["parameter_policy"] == "teacher" else (
            discrete["final_training"]["events"]+discrete["final_heldout"]["events"])
        difference = abs(replayed[pool[row["input_index"]]["call"]]["time"]-row["refined"]["event_time"])
        check.close("continuous_refinement_summary", ref, row["reference_refinement_error"], 1e-14)
        check.close("discrete_continuous_summary", difference, row["discrete_interpolation_vs_continuous_error"], 1e-11)
        continuous_max, refinement_max = max(continuous_max, difference), max(refinement_max, ref)
    continuous_rhs = sum(row[label]["rhs_calls"] for row in result["continuous"] for label in ("ordinary", "refined"))
    if (result["counters_final"]["continuous_rhs_calls"] != continuous_rhs
            or result["counters_final"]["actual_inverse_evaluations"] != expected["actual_inverse_evaluations"]+continuous_rhs
            or result["counters_final"]["actual_newton_iterations"] != 6*(expected["actual_inverse_evaluations"]+continuous_rhs)):
        raise ValueError("retained continuous-reference cost accounting")
    quality = protocol["quality"]
    passed = (final_train[1] <= quality["training_rmse_max"] and final_heldout[1] <= quality["heldout_rmse_max"]
              and final_train[0]/initial_loss <= quality["training_loss_fraction_max"]
              and abs(gain-protocol["teacher_gain"]) <= quality["gain_absolute_error_max"])
    return {"schema": "hcsn-first-event-independent-review-v1", "pass": True,
            "recomputed_scientific_quality_pass": bool(passed), "source_sha256": sha(__file__),
            "protocol_sha256": PROTOCOL_SHA, "official_summary_sha256": RESULT_SHA,
            "official_progress_sha256": PROGRESS_SHA, "runtime_receipt_sha256": sha(directory/"runtime_receipt.json"),
            "all_frozen_source_and_pre_summary_artifact_hashes_verified": True,
            "rollouts_replayed": len(events), "differentiated_rollouts": sum(e["derivative_program"] for e in events.values()),
            "stage_byte_hashes_matched": sum(e["stage_bytes_match"] for e in replayed.values()),
            "fixed_updates_checked": 16, "all_candidates_checked": trial_count, "accepted_candidates": accepted_count,
            "comparison_maximum_absolute_errors": check.maximum, "comparison_counts": check.counts,
            "full_discrete_counts_recomputed": expected, "final_gain": gain,
            "final_training_rmse": final_train[1], "final_heldout_rmse": final_heldout[1],
            "continuous_references_reintegrated": False, "retained_continuous_refinement_max": refinement_max,
            "retained_discrete_continuous_event_difference_max": continuous_max,
            "recorded_optimization_seconds": result["training_seconds"], "recorded_study_seconds": result["study_seconds"],
            "recorded_payload_seconds": completed["payload_seconds"],
            "local_replay_seconds_not_training_comparison": time.perf_counter()-began,
            "scope": "Independent first-discrete-event loop and forward sensitivity, same frozen actual N6/SSPRK field. All original rollouts and candidate decisions replayed; no optimizer rerun or continuous ODE rerun. Fixed-segment derivative, one gain, two train/two heldout drives, no general event-sequence smoothness or optimizer speed claim."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--result-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("fresh independent event review output required")
    try:
        result = verify(args)
    except Exception as error:
        result = {"schema": "hcsn-first-event-independent-review-v1", "pass": False,
                  "error_type": type(error).__name__, "error": str(error), "traceback": traceback.format_exc(),
                  "source_sha256": sha(__file__)}
    with args.output.open("x") as stream:
        stream.write(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({key: result.get(key) for key in ("pass", "recomputed_scientific_quality_pass", "rollouts_replayed", "error")}), flush=True)
    if not result["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
