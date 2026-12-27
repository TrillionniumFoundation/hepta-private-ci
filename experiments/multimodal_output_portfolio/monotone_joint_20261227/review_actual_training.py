"""Independently replay frozen R4 trials with 37-row R3 primitive calls.

Never calls R4 FullBatchMoment or improve; never fits a new candidate.
"""

import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import time

for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"

import numpy as np


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def arrays(path):
    with np.load(path, allow_pickle=False) as archive:
        return {key: archive[key].copy() for key in archive.files}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def run(args):
    started = time.perf_counter()
    seal = json.loads((args.result / "CANDIDATE_SEAL.json").read_text())
    protocol = json.loads(args.protocol.read_text())
    if sha(args.protocol) != seal["source_sha256"]["PROTOCOL.json"]:
        raise AssertionError("R4 protocol hash mismatch")
    if sha(args.train) != seal["original_training_sha256"]:
        raise AssertionError("Original training input hash mismatch")
    for name, expected in seal["frozen_r3_source_sha256"].items():
        if sha(args.r3_source / name) != expected:
            raise AssertionError("R3 source identity mismatch: " + name)
    manifest = json.loads((args.result / "FILE_MANIFEST.json").read_text())
    for name, identity in manifest.items():
        path = args.result / name
        if path.stat().st_size != identity["bytes"] or sha(path) != identity["sha256"]:
            raise AssertionError("Original R4 result member identity mismatch: " + name)
    data = arrays(args.train)
    if len(data["id"]) != 1078 or len(np.unique(data["id"])) != 1078:
        raise AssertionError("Wrong original input population")
    load("reverse_array", args.r3_source / "reverse_array.py")
    joint = load("joint_model", args.r3_source / "joint_model.py")
    counters = {"value_rows": 0, "gradient_rows": 0, "trial_replays": 0}

    def objective(parameters, derivatives=False, retain_rows=False):
        parts, gradient = [], {key: np.zeros_like(value) for key, value in parameters.items()}
        for start in range(0, 1078, 37):
            stop = min(start + 37, 1078)
            _, batch_gradient, row = joint.batch_objective(parameters, data["x"][start:stop],
                data["target"][start:stop], data["label"][start:stop], seal["margin"],
                objective="moment", derivatives=derivatives)
            if derivatives:
                for key in gradient:
                    gradient[key] += batch_gradient[key] * ((stop - start) / 1078)
            parts.append(row)
            counters["gradient_rows" if derivatives else "value_rows"] += stop - start
        rows = {key: np.concatenate([part[key] for part in parts]) for key in parts[0]}
        moment = math.fsum(float(value) for value in rows["moment"]) / 1078
        return moment, gradient if derivatives else None, rows if retain_rows else None

    initial_values = {}
    for arm in protocol["initial_candidates"]:
        path = args.r3_result / (arm + ".npz")
        if sha(path) != seal["initial_candidate_sha256"][arm]:
            raise AssertionError("Frozen R3 initial candidate changed")
        initial_values[arm] = objective(arrays(path))[0]
    selected = min(protocol["initial_candidates"], key=lambda key: initial_values[key])
    if selected != seal["selected_initial"]:
        raise AssertionError("Initial full-training selection did not replay")
    current = arrays(args.result / "selected_initial.npz")
    original = arrays(args.r3_result / (selected + ".npz"))
    if set(current) != set(original) or any(not np.array_equal(current[k], original[k]) for k in current):
        raise AssertionError("Selected initial parameter values changed")
    history = json.loads((args.result / "TRIAL_HISTORY.json").read_text())
    gradients = [event for event in history if event["event"] == "full_gradient"]
    accepted_count, records, max_moment_error, max_gradient_error = 0, [], 0.0, 0.0
    for event in gradients:
        iteration = event["iteration"]
        value, gradient, _ = objective(current, derivatives=True)
        saved_gradient = arrays(args.result / f"gradient_{iteration:03d}.npz")
        if set(saved_gradient) != set(gradient):
            raise AssertionError("Saved gradient keys changed")
        gradient_error = max(float(np.max(np.abs(saved_gradient[key] - gradient[key]))) for key in gradient)
        moment_error = abs(value - event["moment"])
        if gradient_error > 2e-10 or moment_error > 2e-12:
            raise AssertionError("Full population gradient/value does not replay with different chunks")
        max_gradient_error, max_moment_error = max(max_gradient_error, gradient_error), max(max_moment_error, moment_error)
        squared_norm = math.fsum(float(np.sum(g * g)) for g in saved_gradient.values())
        if abs(math.sqrt(squared_norm) - event["gradient_norm"]) > 2e-12:
            raise AssertionError("Recorded gradient norm changed")
        trials = [item for item in history if item["event"] == "trial" and item["iteration"] == iteration]
        starts = [item for item in history if item["event"] == "trial_started" and item["iteration"] == iteration]
        if len(starts) != len(trials) or [item["exponent"] for item in trials] != list(range(len(trials))):
            raise AssertionError("Trial sequence is missing starts, results or exponents")
        for trial_index, trial in enumerate(trials):
            alpha = 2.0 ** (-trial_index)
            candidate = {key: current[key] - alpha * saved_gradient[key] for key in current}
            proposed = objective(candidate)[0]
            error = abs(proposed - trial["trial_moment"])
            max_moment_error = max(max_moment_error, error)
            counters["trial_replays"] += 1
            if trial["step"] != alpha or error > 2e-12 or trial["rejection_failure"] is not None:
                raise AssertionError("A finite recorded trial did not replay")
            rhs = event["moment"] - 1e-4 * alpha * squared_norm
            expected_accept = (trial["trial_moment"] <= rhs and
                               trial["trial_moment"] < event["previous_accepted_moment"] - 1e-12)
            if expected_accept != trial["accepted"] or abs(rhs - trial["armijo_rhs"]) > 2e-14:
                raise AssertionError("Recorded acceptance violates the frozen Armijo/strict-improvement rule")
            if trial["accepted"]:
                if trial_index != len(trials) - 1:
                    raise AssertionError("Trials continued after an accepted point")
                accepted_count += 1
                saved = arrays(args.result / f"accepted_{accepted_count:03d}.npz")
                if set(saved) != set(candidate) or any(not np.array_equal(saved[key], candidate[key]) for key in candidate):
                    raise AssertionError("Saved accepted update is not the recorded gradient step")
                current = saved
        record = {"iteration": iteration, "gradient_max_absolute_error": gradient_error,
                  "moment_absolute_error": moment_error, "trials": len(trials), "accepted_so_far": accepted_count}
        records.append(record)
        with args.output.with_suffix(".progress.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True) + "\n")
    final = arrays(args.result / "retained_parameters.npz")
    if accepted_count != seal["accepted_steps"] or any(not np.array_equal(final[key], current[key]) for key in final):
        raise AssertionError("Retained parameters do not match the accepted sequence")
    final_moment, _, rows = objective(final, retain_rows=True)
    archived = arrays(args.result / "retained_training_law.npz")
    if not np.array_equal(archived.pop("id"), data["id"]):
        raise AssertionError("Retained law IDs changed")
    row_errors = {key: float(np.max(np.abs(rows[key] - archived[key]))) for key in archived}
    if (set(rows) != set(archived) or max(row_errors.values()) > 2e-10 or
            abs(final_moment - seal["retained_moment"]) > 2e-12 or final_moment > initial_values[selected]):
        raise AssertionError("Retained full-law point does not replay or fails empirical improvement")
    result = {"schema": "hepta.ndu.r4-independent-replay.v1", "seed": seal["seed"], "all_passed": True,
              "review_source_sha256": sha(__file__), "result_manifest_sha256": sha(args.result / "FILE_MANIFEST.json"),
              "original_member_count_verified": len(manifest), "replay_chunk_size": 37,
              "training_chunk_size": 32, "initial_values": initial_values, "selected_initial": selected,
              "retained_moment": final_moment, "retained_root_ce": -math.log(final_moment) / 2,
              "root_ce_improvement": math.log(initial_values[selected] / final_moment) / 2,
              "accepted_steps_verified": accepted_count, "maximum_moment_absolute_error": max_moment_error,
              "maximum_gradient_absolute_error": max_gradient_error, "retained_row_max_errors": row_errors,
              "iteration_replays": records, "review_work": counters, "wall_seconds": time.perf_counter() - started,
              "scope": "All original-training trials and gradients replayed from frozen R3 primitives; no new-data evaluation or new parameter fitting"}
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"seed": seal["seed"], "all_passed": True, "sha256": sha(args.output), "review_work": counters}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("result", "train", "r3-source", "r3-result", "protocol", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    try:
        run(args)
    except BaseException as error:
        with args.output.with_suffix(".FAILED.json").open("x", encoding="utf-8") as handle:
            json.dump({"status": "failed", "error_type": type(error).__name__, "error": str(error),
                       "source_sha256": sha(__file__)}, handle, indent=2)
            handle.write("\n")
        raise
