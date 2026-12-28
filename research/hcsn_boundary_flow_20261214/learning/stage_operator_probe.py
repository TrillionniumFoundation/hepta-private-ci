"""Frozen fully observed operator-identification qualification, not a benchmark."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np

import stage_operator_identification as operator


ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = Path(__file__).with_name("stage_operator_protocol_v1.json")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def json_write(path, data):
    with path.open("x") as stream:
        stream.write(json.dumps(data, indent=2, allow_nan=False) + "\n")


def frozen_inputs(case, protocol, seed_offset, batch, steps):
    rng = np.random.Generator(np.random.PCG64(case["seed"] + seed_offset))
    cells = case["cells"]
    lower = np.array(protocol["initial_low"])
    upper = np.array(protocol["initial_high"])
    state = rng.uniform(lower, upper, size=(batch, cells, 4)).reshape(batch, 4 * cells)
    phases = rng.uniform(-np.pi, np.pi, size=(batch, cells))
    frequencies = rng.uniform(.4, 1.7, size=(batch, cells))
    offsets = rng.uniform(-.01, .01, size=(batch, cells))
    drives = np.stack([offsets + .025 * np.sin(phases + frequencies * j * protocol["dt"])
                       for j in range(steps)])
    return state, drives


def teacher_description(case):
    rng = np.random.Generator(np.random.PCG64(case["seed"]))
    cells = case["cells"]
    raw = rng.uniform(-1., 1., size=(cells, cells))
    physical = case["weight_row_norm"] * raw / np.abs(raw).sum(axis=1, keepdims=True)
    noise = case["noise_amplitude"] * np.where(np.arange(cells) % 2, -1., 1.)
    flow = operator.smooth_receiver.SmoothNoisyFlow(2 * physical, noise)
    theta = np.array([.5, case["eta"], case["amplitude"], case["ratio"]])
    return flow, theta, physical, noise


def observed_transitions(flow, theta, initial, drives, dt):
    state = initial.copy()
    observations, following = [], []
    checked = 0
    for drive in drives:
        result, _, _, internal = flow.step(state, theta, dt, drive=drive)
        observations.append(np.stack((internal[0], internal[1], internal[3]), axis=1))
        following.append(result.copy())
        checked += len(internal) * state.shape[0]
        state = result
    return (np.concatenate(observations), np.concatenate(following),
            drives.reshape(-1, flow.cells), checked)


def rollout(flow, theta, initial, drives, dt, checkpoints):
    state = initial.copy()
    output = [state.copy()]
    maximum_projection = 0.
    for index, drive in enumerate(drives, start=1):
        state, _, _, _ = flow.step(state, theta, dt, drive=drive)
        if index in checkpoints:
            output.append(state.copy())
        maximum_projection = max(maximum_projection, flow.max_visited_projection_displacement)
    return np.stack(output), maximum_projection


def one_case(case, protocol, output):
    started = time.perf_counter()
    acquisition_start = time.perf_counter()
    teacher, theta, weights, noise = teacher_description(case)
    initial, drives = frozen_inputs(case, protocol, 1, protocol["train_batch"],
                                    protocol["train_steps"])
    stages, following, held_drives, checked = observed_transitions(
        teacher, theta, initial, drives, protocol["dt"])
    acquisition_seconds = time.perf_counter() - acquisition_start
    acquisition_inverse_calls = teacher.inverse_evaluations
    fit_started = time.perf_counter()
    fitted = operator.identify(stages, following, held_drives, case["amplitude"],
                               noise, protocol["dt"], protocol["maximum_design_condition"],
                               protocol["stage_replay_tolerance"])
    fit_seconds = time.perf_counter() - fit_started
    prediction_started = time.perf_counter()
    test_initial, test_drives = frozen_inputs(case, protocol, 2, protocol["heldout_batch"],
                                              protocol["heldout_steps"])
    fresh_teacher, _, _, _ = teacher_description(case)
    student, student_theta = operator.make_identified_flow(fitted, noise)
    baseline = operator.smooth_receiver.SmoothNoisyFlow(np.zeros_like(weights), noise)
    baseline_theta = np.array([0., .7, case["amplitude"], 2.])
    target, _ = rollout(fresh_teacher, theta, test_initial, test_drives,
                         protocol["dt"], protocol["heldout_checkpoints"])
    predicted, projection = rollout(student, student_theta, test_initial, test_drives,
                                      protocol["dt"], protocol["heldout_checkpoints"])
    initial_prediction, _ = rollout(baseline, baseline_theta, test_initial, test_drives,
                                      protocol["dt"], protocol["heldout_checkpoints"])
    prediction_seconds = time.perf_counter() - prediction_started
    difference = predicted - target
    baseline_difference = initial_prediction - target
    weight_error = fitted["physical_weights"] - weights
    metrics = {"maximum_weight_absolute_error": float(np.max(np.abs(weight_error))),
               "weight_relative_frobenius_error": float(np.linalg.norm(weight_error) / np.linalg.norm(weights)),
               "eta_absolute_error": abs(fitted["eta"] - case["eta"]),
               "ratio_absolute_error": abs(fitted["ratio"] - case["ratio"]),
               "heldout_checkpoint_maximum_error": float(np.max(np.abs(difference))),
               "heldout_checkpoint_rmse": float(np.sqrt(np.mean(difference**2))),
               "baseline_heldout_checkpoint_rmse": float(np.sqrt(np.mean(baseline_difference**2))),
               "heldout_maximum_projection_displacement": projection}
    gates = {name: bool(metrics[name] <= limit) for name, limit in protocol["upper_gates"].items()}
    gates["full_rank"] = fitted["diagnostics"]["design_rank"] == case["cells"]
    gates["weight_budget"] = fitted["diagnostics"]["maximum_row_absolute_sum"] <= .5
    rank_rejection = None
    # An explicit nonidentifiable observation set must be rejected, not fitted.
    repeated = max(case["cells"] + 2, 8)
    try:
        operator.identify(np.repeat(stages[:1], repeated, axis=0),
                          np.repeat(following[:1], repeated, axis=0),
                          np.repeat(held_drives[:1], repeated, axis=0),
                          case["amplitude"], noise, protocol["dt"],
                          protocol["maximum_design_condition"], protocol["stage_replay_tolerance"])
    except ValueError as exc:
        rank_rejection = str(exc)
    gates["rank_deficiency_rejected"] = rank_rejection is not None and "rank deficient" in rank_rejection
    artifact = output / (case["id"] + ".npz")
    if artifact.exists():
        raise FileExistsError(artifact)
    np.savez_compressed(artifact, stages=stages, following=following, drives=held_drives,
                        noise=noise, teacher_weights=weights,
                        identified_weights=fitted["physical_weights"],
                        heldout_initial=test_initial, heldout_drives=test_drives,
                        heldout_target_checkpoints=target,
                        heldout_identified_checkpoints=predicted,
                        heldout_baseline_checkpoints=initial_prediction)
    serial_fitted = {key: (value.tolist() if isinstance(value, np.ndarray) else value)
                    for key, value in fitted.items()}
    result = {"id": case["id"], "status": "pass" if all(gates.values()) else "fail",
              "case": case, "fitted": serial_fitted, "metrics": metrics, "gates": gates,
              "rank_rejection": rank_rejection,
              "cost": {"teacher_observation_acquisition_seconds": acquisition_seconds,
                       "conditional_fit_seconds": fit_seconds,
                       "heldout_teacher_student_baseline_seconds": prediction_seconds,
                       "full_case_seconds_including_artifact_save": time.perf_counter() - started,
                       "acquisition_state_checks": checked,
                       "acquisition_inverse_evaluations": acquisition_inverse_calls,
                       "heldout_total_inverse_evaluations": sum(
                           f.inverse_evaluations for f in (fresh_teacher, student, baseline)),
                       "training_transitions": int(stages.shape[0]),
                       "observed_stage_vectors": int(stages.shape[0] * 3),
                       "observed_binary64_bytes": fitted["diagnostics"]["observed_bytes"]},
              "artifact": {"path": artifact.name, "bytes": artifact.stat().st_size,
                           "sha256": sha(artifact)}}
    json_write(output / (case["id"] + ".json"), result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    protocol = json.loads(PROTOCOL.read_text())
    for name, digest in protocol["source_sha256"].items():
        if sha(ROOT / name) != digest:
            raise ValueError("frozen source identity failed: " + name)
    args.output_dir.mkdir(parents=True, exist_ok=False)
    json_write(args.output_dir / "execution_start.json", {
        "schema": "hcsn-stage-operator-start-v1", "protocol_sha256": sha(PROTOCOL),
        "source_sha256": protocol["source_sha256"],
        "python": sys.version, "numpy": np.__version__, "platform": platform.platform()})
    results, errors = [], []
    for case in protocol["cases"]:
        try:
            result = one_case(case, protocol, args.output_dir)
            results.append(result)
            print(json.dumps({"case": case["id"], "status": result["status"],
                              "metrics": result["metrics"], "cost": result["cost"]}), flush=True)
        except Exception as exc:
            error = {"id": case["id"], "type": type(exc).__name__, "message": str(exc)}
            errors.append(error)
            json_write(args.output_dir / (case["id"] + ".error.json"), error)
            print(json.dumps({"case_error": error}), flush=True)
    summary = {"schema": "hcsn-stage-operator-summary-v1",
               "protocol_sha256": sha(PROTOCOL), "errors": errors,
               "cases": results, "all_pass": not errors and all(r["status"] == "pass" for r in results),
               "case_count": len(results), "full_probe_seconds": time.perf_counter() - started,
               "method_scope": "fully observed actual SSPRK3 stages; known financial field/amplitude/noise",
               "speed_comparison_performed": False,
               "outputs_sha256": {p.name: sha(p) for p in args.output_dir.iterdir() if p.is_file()}}
    json_write(args.output_dir / "summary.json", summary)
    print(json.dumps({"all_pass": summary["all_pass"], "case_count": len(results),
                      "full_probe_seconds": summary["full_probe_seconds"], "errors": errors}), flush=True)
    if not summary["all_pass"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
