"""Frozen same-task comparison of event-prefix identification and original BP.

No fresh inputs exist until an exact published Git source manifest is verified.
Science executes from preserved snapshots. Every method and common cost remains
visible, including both BP starts and full nonlinear validation of the ID result.
"""

import time

PROGRAM_STARTED = time.perf_counter()

import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import traceback

sys.dont_write_bytecode = True

BASE = "research/hcsn_boundary_only_20261219/"
HERE_REL = BASE + "qvi_dynamic_event_id_v1/"
OLD_REL = BASE + "qvi_dynamic_v1/"
PINNED_ORIGINALS = {
    OLD_REL + "PROTOCOL.json": "8b655d3d533bc6f128c6776ab99a1c5a7ecafa25b3077dd9da8b34fdb229e35e",
    OLD_REL + "qvi_dynamic.py": "3c1a1508e3208f8674158e578ee50d86975548ea8abeea117daf9a1ab84cd463",
    OLD_REL + "test_qvi_dynamic.py": "5337b1b7d67ed917441e9f6a6cc1323718460775f749a07aef198647701270f5",
    OLD_REL + "run_training.py": "a2f17d3c49a2a66caca407f0f1e5efcec08aed87454e96de5343cf1d0ac1c2d4",
    BASE + "qvi_boundary_layer.py": "5b5305d000ced35988733901c4f42bf2aa0e2198377fe12eee3d29d768d5eed8",
    "research/hcsn_audit_20261219/causal_population_completion_v1/population_flow.py": "78d46ef1cf7c2b3aae2e54ff9626fe8b04044c23db1ad6a304a85cf64c84bb9d",
    "research/hcsn_audit_20261219/stationary_reset_qvi/two_regime_v1/two_regime.py": "2ec03b120dd68adecea24982c7c10ac9d4f37f5b3d9910ddb829495c2739d8a6",
    "research/hcsn_audit_20261219/stationary_reset_qvi/two_regime_v1/stationary_reset_qvi.py": "34e394e63b1c1d91d8aa43d244ffa23d115abdc337e96dd99cc408f12798fead",
}
SOURCE_PATHS = list(PINNED_ORIGINALS) + [HERE_REL + name for name in
    ("event_identifier.py", "run_qualification.py", "QUALIFICATION_PROTOCOL.json", "THEORY_ZH.md")]
MATCHED_KEYS = ("cell_count", "train_trajectories", "train_steps", "heldout_trajectories",
                "heldout_steps", "parameter_order", "teacher_parameters", "initial_parameters",
                "bounds", "optimizer", "loss_scale", "minimum_train_loss_reduction",
                "minimum_heldout_loss_reduction", "gradient_absolute_tolerance",
                "gradient_difference_step", "mass_tolerance")


def serial(value):
    if isinstance(value, dict):
        return {str(k): serial(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(v) for v in value]
    if hasattr(value, "tolist"):
        return value.tolist()
    return value


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(serial(value), stream, indent=2, allow_nan=False)
        stream.write("\n")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def add_counts(*rows):
    result = {}
    for row in rows:
        for key, value in row.items():
            result[key] = result.get(key, 0) + value
    return result


def failure(error):
    return {"type": type(error).__name__, "message": str(error),
            "partial_evidence": getattr(error, "evidence", None),
            "partial_trace": getattr(error, "partial_trace", None),
            "traceback": traceback.format_exc(),
            "counter_scope": "Only returned traces/calls are counted; missing work inside a failed call is not invented."}


def freeze(repo, output, manifest_path):
    started = time.perf_counter()
    manifest = json.loads(manifest_path.read_text())
    commit = manifest.get("source_commit", "")
    if not re.fullmatch("[0-9a-f]{40}", commit):
        raise ValueError("A full published Git commit is required")
    contents = {path: (repo / path).read_bytes() for path in SOURCE_PATHS}
    hashes = {path: hashlib.sha256(data).hexdigest() for path, data in contents.items()}
    if manifest.get("files") != hashes:
        raise ValueError("Published source manifest differs from exact source bytes")
    if any(hashes[path] != expected for path, expected in PINNED_ORIGINALS.items()):
        raise ValueError("An original frozen BP/model source changed")
    for path, data in contents.items():
        result = subprocess.run(["git", "show", commit + ":" + path], cwd=repo,
                                capture_output=True, check=True)
        if result.stdout != data:
            raise ValueError("Published Git object differs: " + path)
    output.mkdir(parents=True, exist_ok=False)
    snapshot = output / "source_snapshot"
    for path, data in contents.items():
        destination = snapshot / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
    receipt = {"source_commit": commit, "files": hashes, "published_manifest": manifest,
               "exact_git_bytes_verified_before_data": True,
               "source_verification_and_snapshot_seconds": time.perf_counter()-started}
    write_json(output / "SOURCE_BEFORE_DATA.json", receipt)
    return snapshot, receipt


def setup_configuration(training):
    """Count original hidden inverse roundtrips without changing their values."""
    started = time.perf_counter()
    layer, _ = training.model.modules()
    reference = layer.reference()
    original_inverse, original_boundary = layer.inverse_boundary, reference.boundary
    costs = {"analytic_inverse_boundaries": 0, "scalar_qvi_solves": 0, "scalar_root_iterations": 0}
    calls = []

    def counted_boundary(parameters):
        result = original_boundary(parameters)
        costs["scalar_qvi_solves"] += 1
        costs["scalar_root_iterations"] += result["iterations"]
        calls.append({"parameters": copy.deepcopy(parameters), "result": result})
        return result

    def counted_inverse(*args, **kwargs):
        costs["analytic_inverse_boundaries"] += 1
        return original_inverse(*args, **kwargs)

    layer.inverse_boundary, reference.boundary = counted_inverse, counted_boundary
    try:
        config = training.configuration()
    finally:
        layer.inverse_boundary, reference.boundary = original_inverse, original_boundary
    return config, {"seconds": time.perf_counter()-started, "counts": costs,
                    "scalar_calls": calls, "instrumentation_restored": True}


def generate_observations(training, teacher, rng, protocol, directory, np):
    """Retain each requested teacher input before its unchanged forward call."""
    original_forward = training.model.forward
    requests, started = [], time.perf_counter()
    write_json(directory / "TEACHER_CONFIG_BEFORE_GENERATION.json", teacher)

    def recorded_forward(config, u, x0, b0):
        path = directory / ("TEACHER_INPUT_" + str(len(requests)) + ".npz")
        np.savez_compressed(path, u=u, x0=x0, b0=b0)
        requests.append({"path": path.name, "sha256": sha(path), "returned": False})
        result = original_forward(config, u, x0, b0)
        requests[-1]["returned"] = True
        return result

    training.model.forward = recorded_forward
    try:
        train, train_cost = training.observations(teacher, rng, protocol["train_trajectories"], protocol["train_steps"])
        heldout, heldout_cost = training.observations(teacher, rng, protocol["heldout_trajectories"], protocol["heldout_steps"], True)
        return train, heldout, train_cost, heldout_cost, time.perf_counter()-started
    finally:
        training.model.forward = original_forward
        write_json(directory / "GENERATION_REQUESTS.json", {"requests": requests, "instrumentation_restored": True,
                   "seconds_including_input_persistence_before_manifest": time.perf_counter()-started})


def store_prediction(arrays, name, result):
    for field in ("predictions", "boundaries", "mass"):
        arrays[name + "_" + field] = result[field]


def metrics(result, np):
    return {"loss": result["loss"],
            "mass_error": float(np.max(np.abs(result["mass"]-1.)))}


def gradient_check(training, template, train, heldout, arrays, directory, protocol, np):
    started, counts = time.perf_counter(), training.counters()
    initial = np.asarray(protocol["initial_parameters"][0])
    baseline_train = training.objective(template, initial, train, counts, True)
    baseline_test = training.objective(template, initial, heldout, counts)
    step, finite_difference, sides = protocol["gradient_difference_step"], [], []
    for index in range(5):
        shift = np.zeros(5)
        shift[index] = step
        plus = training.objective(template, initial+shift, train, counts)["loss"]
        minus = training.objective(template, initial-shift, train, counts)["loss"]
        finite_difference.append((plus-minus)/(2*step))
        sides.append({"parameter": index, "plus_loss": plus, "minus_loss": minus})
    detached = training.objective(template, initial, train, counts, True, False)["gradient"]
    store_prediction(arrays, "baseline_train", baseline_train)
    store_prediction(arrays, "baseline_heldout", baseline_test)
    record = {"analytic": baseline_train["gradient"], "finite_difference": finite_difference,
              "finite_difference_sides": sides, "detached_feedback_negative_control": detached,
              "maximum_absolute_error": float(np.max(np.abs(baseline_train["gradient"]-finite_difference))),
              "baseline_train_loss": baseline_train["loss"], "baseline_heldout_loss": baseline_test["loss"],
              "counts": counts}
    write_json(directory / "BP_GRADIENT_CHECK.json", record)
    record["phase_seconds_including_record"] = time.perf_counter()-started
    return record


def fit_bp(training, template, train, arrays, directory, protocol, np, minimize):
    started, attempts = time.perf_counter(), []
    for index, initial in enumerate(protocol["initial_parameters"]):
        clock, history, costs = time.perf_counter(), [], training.counters()
        attempt = {"index": index, "initial_parameters": initial}

        def objective(values):
            entry = {"parameters": values.copy(), "status": "requested",
                     "requested_elapsed_seconds": time.perf_counter()-clock}
            history.append(entry)
            try:
                result = training.objective(template, values, train, costs, True)
            except Exception as error:
                entry.update({"status": "failed", "failure": failure(error)})
                raise
            entry.update({"status": "returned", "loss": result["loss"], "gradient": result["gradient"].copy(),
                          "elapsed_seconds": time.perf_counter()-clock})
            return result["loss"], result["gradient"]

        try:
            options = dict(protocol["optimizer"])
            optimizer = options.pop("method")
            optimized = minimize(objective, np.asarray(initial), jac=True, method=optimizer,
                                 bounds=protocol["bounds"], options=options)
            final = training.objective(template, optimized.x, train, costs, True)
            attempt.update({"status": "candidate", "parameters": optimized.x,
                            "train_loss": final["loss"], "train_mass_error": metrics(final, np)["mass_error"],
                            "final_train_gradient": final["gradient"],
                            "optimizer_success": bool(optimized.success),
                            "optimizer_message": str(optimized.message), "optimizer_iterations": int(optimized.nit),
                            "optimizer_function_evaluations": int(optimized.nfev)})
            store_prediction(arrays, f"bp_attempt_{index}_train", final)
        except Exception as error:
            attempt.update({"status": "failed", "failure": failure(error)})
        attempt.update({"history": history, "counts": costs, "seconds_before_persistence": time.perf_counter()-clock})
        write_json(directory / f"BP_ATTEMPT_{index}_BEFORE_HELDOUT.json", attempt)
        attempts.append(attempt)
    candidates = [x for x in attempts if x["status"] == "candidate"]
    selected = min(candidates, key=lambda x: x["train_loss"])["index"] if candidates else None
    selection = {"selected_attempt": selected, "criterion": "minimum final training loss only",
                 "candidate_heldout_losses_available": False,
                 "train_losses": [{"index": a["index"], "loss": a.get("train_loss")} for a in attempts]}
    write_json(directory / "BP_SELECTION_BEFORE_HELDOUT.json", selection)
    return {"attempts": attempts, "selection": selection,
            "fitting_counts": add_counts(*(a["counts"] for a in attempts)),
            "fitting_phase_seconds": time.perf_counter()-started}


def fit_id(training, method, template, train, arrays, directory, protocol, np):
    started = time.perf_counter()
    known = method.mask_unknowns(template)
    payload = {"known_config": known, "observations": train, "parameter_bounds": protocol["bounds"],
               "thresholds": protocol["id_thresholds"]}
    payload_path = directory / "ID_KNOWN_ONLY_PAYLOAD.json"
    write_json(payload_path, payload)
    record = {"payload_sha256": sha(payload_path), "learner_observation_keys": list(train[0]),
              "teacher_config_or_states_passed": False}
    counts = training.counters()
    try:
        result = method.identify(known, train, parameter_bounds=protocol["bounds"], thresholds=protocol["id_thresholds"])
        record["identification"] = result
        write_json(directory / "ID_CANDIDATE_BEFORE_FULL_REPLAY.json", result)
        validation_started = time.perf_counter()
        final = training.objective(template, result["parameters"], train, counts)
        record.update({"status": "candidate", "train": metrics(final, np),
                       "train_validation_seconds": time.perf_counter()-validation_started})
        store_prediction(arrays, "id_train", final)
    except Exception as error:
        record.update({"status": "rejected_or_failed", "failure": failure(error)})
    record["train_validation_counts"] = counts
    write_json(directory / "ID_TRAIN_BEFORE_HELDOUT.json", record)
    record["fitting_and_train_validation_phase_seconds"] = time.perf_counter()-started
    return record


def verify_candidates(training, template, heldout, bp, identified, arrays, protocol, order, np):
    for name in order:
        clock, counts = time.perf_counter(), training.counters()
        if name == "bp":
            for attempt in bp["attempts"]:
                if attempt["status"] != "candidate":
                    continue
                try:
                    result = training.objective(template, attempt["parameters"], heldout, counts)
                    attempt["heldout"] = metrics(result, np)
                    store_prediction(arrays, f"bp_attempt_{attempt['index']}_heldout", result)
                except Exception as error:
                    attempt["heldout_failure"] = failure(error)
            bp["heldout_validation_counts"] = counts
            bp["heldout_validation_seconds"] = time.perf_counter()-clock
        else:
            if identified["status"] == "candidate":
                try:
                    result = training.objective(template, identified["identification"]["parameters"], heldout, counts)
                    identified["heldout"] = metrics(result, np)
                    store_prediction(arrays, "id_heldout", result)
                except Exception as error:
                    identified["heldout_failure"] = failure(error)
            identified["heldout_validation_counts"] = counts
            identified["heldout_validation_seconds"] = time.perf_counter()-clock


def seed_run(seed, directory, training, method, protocol, np, minimize):
    started, arrays = time.perf_counter(), {}
    template, setup = setup_configuration(training)
    teacher = training.with_parameters(template, protocol["teacher_parameters"])
    rng = np.random.default_rng(seed)
    raw_train, raw_heldout, train_cost, heldout_cost, generation_seconds = generate_observations(
        training, teacher, rng, protocol, directory, np)
    for prefix, data in (("train", raw_train), ("heldout", raw_heldout)):
        for key in data[0]:
            arrays[prefix+"_"+key] = np.stack([item[key] for item in data])
    # Raw labels and hidden trajectories are persisted before either learner runs.
    np.savez_compressed(directory / "COMMON_DATA_BEFORE_LEARNING.npz", **arrays)
    train, heldout = training.learner_data(raw_train), training.learner_data(raw_heldout)
    check = gradient_check(training, template, train, heldout, arrays, directory, protocol, np)
    bp, identified = None, None
    order = protocol["method_order"][str(seed)]
    for name in order:
        if name == "bp":
            bp = fit_bp(training, template, train, arrays, directory, protocol, np, minimize)
        else:
            identified = fit_id(training, method, template, train, arrays, directory, protocol, np)
    write_json(directory / "BOTH_METHODS_FINALIZED_BEFORE_CANDIDATE_HELDOUT.json",
               {"bp_selected_attempt": bp["selection"]["selected_attempt"], "id_status": identified["status"],
                "id_parameters": identified.get("identification", {}).get("parameters"),
                "baseline_heldout_was_computed_in_original_gradient_check": True})
    verify_candidates(training, template, heldout, bp, identified, arrays, protocol, order, np)
    bp["gradient_check"] = check
    bp["total_counts"] = add_counts(check["counts"], bp["fitting_counts"], bp["heldout_validation_counts"])
    bp["exclusive_method_phase_seconds"] = (check["phase_seconds_including_record"] + bp["fitting_phase_seconds"]
                                               + bp["heldout_validation_seconds"])
    partial_id = identified.get("identification", identified.get("failure", {}).get("partial_evidence") or {})
    identified["total_counts"] = add_counts(partial_id.get("counts", {}), identified["train_validation_counts"],
                                            identified["heldout_validation_counts"])
    identified["exclusive_method_phase_seconds"] = (identified["fitting_and_train_validation_phase_seconds"]
                                                       + identified["heldout_validation_seconds"])
    gates = {"bp_gradient": check["maximum_absolute_error"] <= protocol["gradient_absolute_tolerance"],
             "both_bp_attempts_completed": all(a["status"] == "candidate" and "heldout" in a for a in bp["attempts"]),
             "id_returned_candidate": identified["status"] == "candidate" and "heldout" in identified}
    selected = bp["selection"]["selected_attempt"]
    winner = bp["attempts"][selected] if selected is not None else None
    if winner is not None and "heldout" in winner:
        gates["bp_original_quality"] = (check["baseline_train_loss"] / max(winner["train_loss"], np.finfo(float).tiny)
                                         >= protocol["minimum_train_loss_reduction"]
                                         and check["baseline_heldout_loss"] / max(winner["heldout"]["loss"], np.finfo(float).tiny)
                                         >= protocol["minimum_heldout_loss_reduction"]
                                         and winner["heldout"]["mass_error"] <= protocol["mass_tolerance"])
        gates["bp_matched_quality"] = (winner["train_loss"] <= protocol["matched_train_loss_ceiling"]
                                      and winner["heldout"]["loss"] <= protocol["matched_heldout_loss_ceiling"])
    if gates["id_returned_candidate"]:
        # Parameter truth is an external score only after both methods finalized.
        error = float(np.max(np.abs(identified["identification"]["parameters"]-np.asarray(protocol["teacher_parameters"]))))
        identified["external_parameter_maximum_error"] = error
        gates["id_parameter_recovery"] = error <= protocol["id_parameter_absolute_tolerance"]
        gates["id_prefix_consistency"] = bool(identified["identification"]["prefix_consistency_passed"])
        gates["id_matched_quality"] = (identified["train"]["loss"] <= protocol["matched_train_loss_ceiling"]
                                      and identified["heldout"]["loss"] <= protocol["matched_heldout_loss_ceiling"]
                                      and max(identified["train"]["mass_error"], identified["heldout"]["mass_error"])
                                      <= protocol["mass_tolerance"])
    np.savez_compressed(directory / "ALL_RAW_ARRAYS.npz", **arrays)
    elapsed = time.perf_counter()-started
    report = {"seed": seed, "passed": all(gates.values()) and len(gates) == 8, "gates": gates,
              "protocol": protocol, "template_config": template, "teacher_config": teacher,
              "setup": setup, "generation_seconds": generation_seconds,
              "generation_counts": {"train": train_cost, "heldout": heldout_cost},
              "bp": bp, "id": identified, "method_order": order,
              "seed_wall_before_summary_seconds": elapsed,
              "seed_common_and_persistence_seconds": elapsed-bp["exclusive_method_phase_seconds"]-identified["exclusive_method_phase_seconds"],
              "full_cost_counter_totals": add_counts(setup["counts"], train_cost, heldout_cost,
                                                       bp["total_counts"], identified["total_counts"])}
    write_json(directory / "SUMMARY.json", report)
    return report


def worker(snapshot, output, receipt, outer_start):
    import numpy as np
    import scipy
    from scipy.optimize import minimize

    protocol = json.loads((snapshot / HERE_REL / "QUALIFICATION_PROTOCOL.json").read_text())
    sys.path.insert(0, str(snapshot / OLD_REL))
    training = load(snapshot / OLD_REL / "run_training.py", "_matched_original_training")
    method = load(snapshot / HERE_REL / "event_identifier.py", "_matched_event_identifier")
    if any(protocol[key] != training.PROTOCOL[key] for key in MATCHED_KEYS):
        raise ValueError("A task, original starting point, objective or optimizer budget differs")
    if protocol["id_thresholds"] != method.DEFAULT_THRESHOLDS or protocol["qualification_seeds"] != [3401, 3402, 3403]:
        raise ValueError("Frozen thresholds or seed reservation differs")
    if Path(training.model.__file__).resolve() != (snapshot / OLD_REL / "qvi_dynamic.py").resolve():
        raise ValueError("Original training imported a model outside its frozen snapshot")
    # Warm imports only, before any input generation. Their full cost is common.
    training.model.modules()[0].reference()
    method.modules()[1].reference()
    write_json(output / "ENVIRONMENT_BEFORE_DATA.json", {
        "python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
        "platform": platform.platform(), "cpu_count": os.cpu_count(),
        "thread_settings": {key: os.environ.get(key) for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")},
        "all_task_and_budget_fields_equal_original": True,
        "elapsed_before_first_data_seconds": time.perf_counter()-outer_start})
    results = []
    for seed in protocol["qualification_seeds"]:
        directory = output / ("seed_"+str(seed))
        directory.mkdir(exist_ok=False)
        clock = time.perf_counter()
        try:
            report = seed_run(seed, directory, training, method, protocol, np, minimize)
        except Exception as error:
            report = {"seed": seed, "passed": False, "failure": failure(error),
                      "failed_seed_seconds": time.perf_counter()-clock,
                      "retained_artifacts": sorted(p.name for p in directory.iterdir())}
            write_json(directory / "FAILURE.json", report)
        results.append(report)
        print(json.dumps({"seed": seed, "passed": report["passed"]}), flush=True)
    unchanged = all(sha(snapshot / path) == digest for path, digest in receipt["files"].items())
    measured = time.perf_counter()-outer_start
    bp_seconds = sum(r.get("bp", {}).get("exclusive_method_phase_seconds", 0.) for r in results)
    id_seconds = sum(r.get("id", {}).get("exclusive_method_phase_seconds", 0.) for r in results)
    common = measured-bp_seconds-id_seconds
    complete = all("bp" in r and "id" in r for r in results)
    qualified = unchanged and all(r["passed"] for r in results)
    report = {"schema": "hcsn.event-id.matched-qualification-result.v1", "source_commit": receipt["source_commit"],
              "passed": qualified, "sources_unchanged": unchanged,
              "all_seeds_retained": True, "seeds": results,
              "timing": {"workflow_before_final_summary_seconds": measured,
                         "bp_exclusive_method_phase_seconds": bp_seconds, "id_exclusive_method_phase_seconds": id_seconds,
                         "common_and_persistence_seconds": common,
                         "bp_common_cost_inclusive_seconds": common+bp_seconds,
                         "id_common_cost_inclusive_seconds": common+id_seconds,
                         "common_cost_inclusive_bp_over_id_ratio": (common+bp_seconds)/(common+id_seconds) if complete and qualified else None,
                         "complete_method_phase_accounting": complete,
                         "accounting_scope": "Same-process paired workflow. Full measured common cost is charged to each arm; final summary/manifest and outer packaging are additionally reported by the process/controller receipt. If a seed fails before its report, unsegmented time remains common and no ratio is reported."},
              "claims": protocol["claims"]}
    write_json(output / "SUMMARY.json", report)
    write_json(output / "FILES.json", [{"path": str(p.relative_to(output)), "sha256": sha(p), "bytes": p.stat().st_size}
                                      for p in sorted(output.rglob("*")) if p.is_file()])
    print(json.dumps({"passed": report["passed"], "seeds": len(results),
                      "worker_seconds_including_summary_and_manifest": time.perf_counter()-outer_start}), flush=True)
    return 0 if report["passed"] else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-manifest", type=Path, required=True)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[3]
    output = args.output.resolve()
    snapshot, receipt = freeze(repo, output, args.source_manifest)
    frozen_runner = load(snapshot / HERE_REL / "run_qualification.py", "_matched_frozen_science_runner")
    try:
        return frozen_runner.worker(snapshot, output, receipt, PROGRAM_STARTED)
    except Exception as error:
        write_json(output / "WORKER_FAILURE.json", failure(error))
        raise


if __name__ == "__main__":
    raise SystemExit(main())
