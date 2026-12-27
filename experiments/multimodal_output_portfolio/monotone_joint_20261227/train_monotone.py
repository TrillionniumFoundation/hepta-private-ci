"""Bounded R4 training diagnostic on sealed R3 coefficients and original train."""

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import resource
import sys
import time

for _variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_variable] = "1"

import numpy as np


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def identity(value):
    value = np.ascontiguousarray(value)
    header = json.dumps({"shape": list(value.shape), "dtype": value.dtype.str}, sort_keys=True).encode()
    return hashlib.sha256(header + b"\0" + value.tobytes()).hexdigest()


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def save_arrays(path, arrays):
    with Path(path).open("xb") as handle:
        np.savez_compressed(handle, **arrays)


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def own_sources():
    return {name: digest(Path(__file__).with_name(name))
            for name in ("monotone_method.py", "train_monotone.py", "PROTOCOL.json")}


def run(args):
    started, cpu_started = time.monotonic(), time.process_time()
    args.output.mkdir(parents=True, exist_ok=False)
    phase, sources, oracle, candidate_paths, inputs = "source_identity", {}, None, {}, {}
    try:
        sources = own_sources()
        protocol = json.loads(Path(__file__).with_name("PROTOCOL.json").read_text())
        if args.seed not in protocol["checkpoint_seeds"]:
            raise ValueError("Checkpoint seed is not registered")
        model, contract = protocol["model"], protocol["optimizer"]
        collection = args.collections / ("r3_seed" + str(args.seed))
        r3, result = collection / "r3", collection / "result"
        r3_sources = {name: digest(r3 / name) for name in protocol["frozen_r3_sources"]}
        if r3_sources != protocol["frozen_r3_sources"]:
            raise ValueError("R3 source identity differs")
        seal_path = result / "CANDIDATE_SEAL.json"
        if digest(seal_path) != protocol["r3_candidate_seal_sha256"][str(args.seed)]:
            raise ValueError("Frozen R3 candidate seal identity differs")
        seal = json.loads(seal_path.read_text())
        if (seal["seed"] != args.seed or seal["source_sha256"] != r3_sources
                or seal["margin"] != model["fixed_controller_margin"] or (result / "FAILED_RUN.json").exists()):
            raise ValueError("Invalid frozen R3 candidate metadata")
        inputs["r3_seal_sha256"] = digest(seal_path)
        phase = "load_training"
        if digest(args.train) != protocol["original_training"]["sha256"]:
            raise ValueError("Only the pinned original training file is accepted")
        with np.load(args.train, allow_pickle=False) as archive:
            data = {key: archive[key].copy() for key in archive.files}
        count = protocol["original_training"]["rows"]
        if set(data) != {"id", "x", "target", "label"} or len(data["id"]) != count or len(np.unique(data["id"])) != count:
            raise ValueError("Original training row count or IDs differ")
        inputs["training_array_identities"] = {key: identity(value) for key, value in data.items()}
        if inputs["training_array_identities"] != seal["training_array_identities"]:
            raise ValueError("Original training arrays differ from the frozen R3 inputs")
        for value in data.values():
            value.setflags(write=False)
        phase = "load_candidates"
        method = load_module("monotone_method", Path(__file__).with_name("monotone_method.py"))
        load_module("reverse_array", r3 / "reverse_array.py")
        joint = load_module("joint_model", r3 / "joint_model.py")
        if (joint.ETA != model["eta"] or joint.FEE != model["fee_per_linear_mac"]
                or joint.TEMPERATURE != model["temperature"] or joint.COSTS != model["costs"]):
            raise ValueError("Frozen objective/cost constants differ")
        candidates = {}
        for arm in protocol["initial_candidates"]:
            path = result / (arm + ".npz")
            expected = protocol["candidate_sha256"][str(args.seed)][arm]
            if digest(path) != expected or seal["candidate_files"][arm] != expected:
                raise ValueError("Frozen R3 coefficient identity differs: " + arm)
            candidate_paths[arm] = path
            with np.load(path, allow_pickle=False) as archive:
                candidates[arm] = method.frozen_copy({key: archive[key] for key in archive.files})
            joint.parameter_nodes(candidates[arm], False)
            if sum(value.size for value in candidates[arm].values()) != model["parameters"]:
                raise ValueError("Joint parameter count differs")
        oracle = method.FullBatchMoment(joint, data, seal["margin"], contract["objective_batch_rows"])
        phase = "initial_full_training_selection"
        initial_values = {arm: oracle.value(candidates[arm]) for arm in protocol["initial_candidates"]}
        initial_arm = min(protocol["initial_candidates"], key=lambda arm: initial_values[arm])
        initial, initial_value = candidates[initial_arm], initial_values[initial_arm]
        save_arrays(args.output / "selected_initial.npz", initial)
        write_json(args.output / "INITIAL_COMPARISON.json", {
            "seed": args.seed, "moment": initial_values, "selected_arm": initial_arm,
            "candidate_sha256": protocol["candidate_sha256"][str(args.seed)],
            "tie_rule": "First in fixed initial_candidates order, joint_moment",
            "selection_population": "All1078 original training rows only"})

        def emit(event):
            with (args.output / "progress.jsonl").open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(event, sort_keys=True, allow_nan=False) + "\n")

        def save_gradient(iteration, gradient):
            save_arrays(args.output / ("gradient_" + str(iteration).zfill(3) + ".npz"), gradient)

        def save_candidate(step, parameters):
            save_arrays(args.output / ("accepted_" + str(step).zfill(3) + ".npz"), parameters)

        phase = "full_training_armijo"
        solution = method.improve(initial, initial_value, oracle, contract, emit, save_gradient, save_candidate)
        write_json(args.output / "TRIAL_HISTORY.json", solution["history"])
        phase = "final_full_training_recheck"
        final_value, rows = oracle.value_rows(solution["parameters"])
        if (final_value > initial_value
                or abs(final_value - solution["recorded_final_moment"]) > contract["fixed_objective_consistency_tolerance"]):
            raise AssertionError("Retained candidate failed the full-training monotonicity/repeatability recheck")
        if set(rows) != {"moment", "quality", "macs", "mass", "net"} or any(len(row) != count for row in rows.values()):
            raise AssertionError("Final complete-training summaries are incomplete")
        save_arrays(args.output / "retained_parameters.npz", solution["parameters"])
        save_arrays(args.output / "retained_training_law.npz", {"id": data["id"], **rows})
        phase = "unchanged_input_identity"
        if own_sources() != sources or digest(args.train) != protocol["original_training"]["sha256"]:
            raise AssertionError("Source or original training identity changed during execution")
        if digest(seal_path) != inputs["r3_seal_sha256"]:
            raise AssertionError("Frozen R3 seal changed during execution")
        for name, expected in r3_sources.items():
            if digest(r3 / name) != expected:
                raise AssertionError("Frozen R3 source changed: " + name)
        for arm, path in candidate_paths.items():
            if digest(path) != protocol["candidate_sha256"][str(args.seed)][arm]:
                raise AssertionError("Frozen R3 candidate changed: " + arm)
        phase = "candidate_seal"
        retained = solution["parameters"]
        record = {
            "schema": "hepta.ndu.full-training-monotone.candidate-seal.v1", "seed": args.seed,
            "created_utc": datetime.now(timezone.utc).isoformat(), "source_sha256": sources,
            "frozen_r3_source_sha256": r3_sources, "input_identities": inputs,
            "original_training_sha256": protocol["original_training"]["sha256"],
            "initial_candidate_sha256": protocol["candidate_sha256"][str(args.seed)],
            "retained_parameters_sha256": digest(args.output / "retained_parameters.npz"),
            "retained_training_law_sha256": digest(args.output / "retained_training_law.npz"),
            "training_rows": count, "complete_leaves_per_input": model["complete_leaves_per_input"],
            "margin": seal["margin"], "initial_moments": initial_values, "selected_initial": initial_arm,
            "selected_initial_moment": initial_value, "retained_moment": final_value,
            "initial_root_ce": -math.log(initial_value) / joint.ETA,
            "retained_root_ce": -math.log(final_value) / joint.ETA,
            "root_ce_improvement": math.log(initial_value / final_value) / joint.ETA,
            "accepted_steps": solution["accepted_steps"], "termination": solution["status"],
            "final_recheck_difference": final_value - solution["recorded_final_moment"],
            "generator_delta_l2": math.sqrt(math.fsum(float(np.sum((retained[k] - initial[k]) ** 2))
                                                       for k in retained if k.startswith("g/"))),
            "controller_delta_l2": math.sqrt(math.fsum(float(np.sum((retained[k] - initial[k]) ** 2))
                                                        for k in retained if k.startswith("p/"))),
            "training_summary": {"mean_quality": float(rows["quality"].mean()), "mean_net": float(rows["net"].mean()),
                                 "mean_selected_linear_macs": float(rows["macs"].mean()),
                                 "mean_conditional_ce": float((-np.log(rows["moment"]) / joint.ETA).mean()),
                                 "maximum_mass_error": float(np.max(np.abs(rows["mass"] - 1.0)))},
            "work": oracle.dense_ledger(),
            "wall_seconds_before_seal_write": time.monotonic() - started,
            "process_cpu_seconds_before_seal_write": time.process_time() - cpu_started,
            "max_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "environment": {"python": platform.python_version(), "numpy": np.__version__, "platform": platform.platform(),
                            "blas_threads": {key: os.environ[key] for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")}},
            "new_evaluation_data_read": False, "frozen_r2_r3_candidates_modified": False,
            "frozen_21_comparison_family_modified": False,
            "guarantee_scope": solution["guarantee_scope"],
        }
        write_json(args.output / "CANDIDATE_SEAL.json", record)
        phase = "file_manifest"
        write_json(args.output / "FILE_MANIFEST.json", {path.name: {"bytes": path.stat().st_size, "sha256": digest(path)}
                   for path in sorted(args.output.iterdir()) if path.is_file()})
        print(json.dumps({"seed": args.seed, "status": solution["status"], "accepted_steps": solution["accepted_steps"],
                          "initial_root_ce": record["initial_root_ce"], "retained_root_ce": record["retained_root_ce"]}), flush=True)
        return record
    except BaseException as error:
        write_json(args.output / "FAILED_RUN.json", {
            "seed": args.seed, "phase": phase, "error_type": type(error).__name__, "error": str(error),
            "source_sha256": sources, "input_identities": inputs,
            "completed_work": None if oracle is None else oracle.dense_ledger(),
            "partial_artifacts_preserved": True, "new_evaluation_data_read": False,
            "wall_seconds_before_failure_write": time.monotonic() - started,
            "process_cpu_seconds_before_failure_write": time.process_time() - cpu_started})
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--collections", type=Path, required=True)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())
