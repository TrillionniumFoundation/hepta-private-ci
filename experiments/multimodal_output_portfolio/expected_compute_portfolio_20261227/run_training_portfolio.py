"""Fixed-law portfolio study and bounded original-input whole-policy audit."""

import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import random
import resource
import sys
import time

for _variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_variable] = "1"

import numpy as np

from portfolio_method import exact_stored_mean, execute_whole_policy, packed, solve_portfolio, unpacked


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def identity(value):
    value = np.ascontiguousarray(value)
    header = json.dumps({"shape": list(value.shape), "dtype": value.dtype.str}, sort_keys=True).encode()
    return hashlib.sha256(header + b"\0" + value.tobytes()).hexdigest()


def write_json(path, data):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def append_json(path, data):
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(data, sort_keys=True, allow_nan=False) + "\n")


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def load_fixed_inputs(args, protocol):
    bindings = {str(args.train): protocol["original_training"]["sha256"],
                str(args.numpy_model): protocol["reference_numpy_model"]["sha256"]}
    for candidate in protocol["candidates"]:
        collection = args.collections / ("r3_seed" + str(candidate["seed"]))
        for name, expected in protocol["frozen_r3_sources"].items():
            bindings[str(collection / "r3" / name)] = expected
        result = collection / "result"
        bindings[str(result / "CANDIDATE_SEAL.json")] = candidate["candidate_seal_sha256"]
        bindings[str(result / (candidate["model"] + ".npz"))] = candidate["parameters_sha256"]
        bindings[str(result / (candidate["model"] + "_training_law.npz"))] = candidate["training_law_sha256"]
        if (result / "FAILED_RUN.json").exists():
            raise ValueError("A failed R3 collection cannot be used as a frozen candidate")
    for path, expected in bindings.items():
        if sha(path) != expected:
            raise ValueError("Pinned input/source identity mismatch: " + path)
    with np.load(args.train, allow_pickle=False) as archive:
        data = {key: archive[key].copy() for key in archive.files}
    count = protocol["original_training"]["rows"]
    if set(data) != {"x", "target", "label", "id"} or len(data["id"]) != count or len(np.unique(data["id"])) != count:
        raise ValueError("Original training data layout or identity count changed")
    training_identities = {key: identity(value) for key, value in data.items()}
    for value in data.values():
        value.setflags(write=False)
    coefficients, seals = {}, {}
    for candidate in protocol["candidates"]:
        result = args.collections / ("r3_seed" + str(candidate["seed"])) / "result"
        if candidate["seed"] not in seals:
            seal = json.loads((result / "CANDIDATE_SEAL.json").read_text())
            if (seal["seed"] != candidate["seed"] or seal["training_array_identities"] != training_identities
                    or seal["source_sha256"] != protocol["frozen_r3_sources"]
                    or seal["margin"] != protocol["execution_semantics"]["fixed_controller_margin"]):
                raise ValueError("R3 seal differs from the fixed study profile")
            seals[candidate["seed"]] = seal
        with np.load(result / (candidate["model"] + "_training_law.npz"), allow_pickle=False) as archive:
            if not np.array_equal(archive["id"], data["id"]):
                raise ValueError("Archived complete law has different input IDs")
            moment, cost, mass = archive["moment"], archive["macs"], archive["mass"]
            if any(value.shape != (count,) or value.dtype != np.float64 or not np.isfinite(value).all()
                   for value in (moment, cost, mass)):
                raise ValueError("Invalid archived F64 complete-law arrays")
            if ((moment <= 0).any() or (cost < 5992 - 2e-8).any() or (cost > 14220 + 2e-8).any()
                    or np.max(np.abs(mass - 1.0)) > 2e-12):
                raise ValueError("Archived probability or selected-MAC range check failed")
            coefficients[candidate["id"]] = {"moment": exact_stored_mean(moment), "compute": exact_stored_mean(cost),
                                              "maximum_archived_mass_error": float(np.max(np.abs(mass - 1.0))),
                                              "source": candidate}
    return data, coefficients, bindings, training_identities


def solve_registered_grid(protocol, coefficients, output):
    results = []
    eta = protocol["objective"]["eta"]
    for pool_index, pool in enumerate(protocol["pools"]):
        names = pool["candidate_ids"]
        moments = [coefficients[name]["moment"] for name in names]
        costs = [coefficients[name]["compute"] for name in names]
        best_all = min(range(len(names)), key=lambda k: (moments[k], costs[k], names[k]))
        for budget_index, budget in enumerate(protocol["budget_grid"]):
            solution = solve_portfolio(names, moments, costs, budget, eta)
            solution.update(pool=pool["name"], pool_index=pool_index, budget_index=budget_index)
            solution["best_unconstrained_pure"] = {"name": names[best_all], "moment": packed(moments[best_all]),
                                                   "expected_compute": packed(costs[best_all])}
            if solution["status"] == "optimal":
                eligible = [k for k in range(len(names)) if costs[k] <= budget]
                best = min(eligible, key=lambda k: (moments[k], costs[k], names[k]))
                value = unpacked(solution["objective_moment"])
                if not moments[best_all] <= value <= moments[best]:
                    raise AssertionError("Portfolio result is inconsistent with its pure-candidate comparisons")
                solution["best_budget_feasible_pure"] = {"name": names[best], "moment": packed(moments[best]),
                                                          "expected_compute": packed(costs[best])}
                solution["CE_gain_vs_budget_feasible_pure"] = math.log(float(moments[best] / value)) / eta
                solution["CE_change_vs_best_unconstrained_pure"] = math.log(float(moments[best_all] / value)) / eta
            else:
                solution["best_budget_feasible_pure"] = None
            append_json(output / "solutions.progress.jsonl", solution)
            results.append(solution)
    return results


def load_resident_pool(args, protocol):
    started = time.perf_counter()
    source = args.collections / "r3_seed1103/r3"
    load_module("reverse_array", source / "reverse_array.py")
    joint = load_module("joint_model", source / "joint_model.py")
    execution = load_module("portfolio_fixed_execution", source / "execution.py")
    model = load_module("portfolio_reference_numpy", args.numpy_model)
    if joint.ETA != 2.0 or joint.FEE != 5e-6 or joint.TEMPERATURE != 0.05 or joint.BUDGET != 18000:
        raise ValueError("Frozen F64 objective/profile constants differ")
    pool = {}
    for candidate in protocol["candidates"]:
        path = args.collections / ("r3_seed" + str(candidate["seed"])) / "result" / (candidate["model"] + ".npz")
        with np.load(path, allow_pickle=False) as archive:
            params = {key: archive[key].copy() for key in archive.files}
        joint.parameter_nodes(params, False)
        if sum(value.size for value in params.values()) != 18220:
            raise ValueError("Candidate parameter count changed")
        for value in params.values():
            value.setflags(write=False)
        pool[candidate["id"]] = params
    memory = sum(value.nbytes for parameters in pool.values() for value in parameters.values())
    if memory != 1311840:
        raise AssertionError("Resident fixed candidate pool raw-byte count changed")
    return pool, execution, model, {"raw_parameter_bytes": memory, "pool_load_wall_seconds": time.perf_counter() - started,
                                  "all_candidates_preloaded_before_dispatch": True,
                                  "scope": "Cold load is measured once outside the dense-MAC budget; selector/dispatch wall work remains separate"}


def audit_registered_dispatch(protocol, data, solutions, pool, execution, model, output, counters):
    names = [candidate["id"] for candidate in protocol["candidates"]]
    rows = {key: [] for key in ("input_id", "pool_index", "budget_index", "candidate_index", "token", "macs",
                               "quality", "net", "moment", "selector_bits", "selector_rejections", "model_choice_calls", "image")}
    semantics = protocol["execution_semantics"]
    route_costs = {"STOP": 5992, "T": 9292, "TI": 14220, "I": 11020, "IT": 14220}
    image_stream = output / "AUDIT_IMAGES.f64le"
    write_json(output / "AUDIT_IMAGE_STREAM_LAYOUT.json", {
        "dtype": "<f8", "pixels_per_record": 64, "bytes_per_record": 512,
        "index": "audit_index in AUDIT_TRACES.jsonl; image written and closed before its trace",
        "failure_rule": "Retain any final incomplete/unindexed bytes and interpret only complete records with completed trace IDs"})

    class CountedChoices:
        def __init__(self, seed_parts):
            self.generator, self.calls = np.random.default_rng(np.random.SeedSequence(seed_parts)), 0

        def choice(self, *args, **kwargs):
            self.calls += 1
            return self.generator.choice(*args, **kwargs)

    for solution in solutions:
        if solution["status"] != "optimal":
            continue
        group, budget_index = solution["pool_index"], solution["budget_index"]
        for row in range(16):
            selector = random.Random(semantics["selector_seed_base"] + group * 1000000 + budget_index * 1000 + row)
            generator = CountedChoices([semantics["model_seed_sequence_prefix"], group, budget_index, row])

            def dispatch(candidate_id, observed):
                return execution.rollout(pool[candidate_id], observed, semantics["fixed_controller_margin"], generator, model)

            actual = execute_whole_policy(solution, data["x"][row], selector, dispatch)
            result, selection = actual["output"], actual["selection"]
            selected = selection["selected_policy"]
            if result["macs"] != route_costs[result["route"]] or result["macs"] > 18000:
                raise AssertionError("Existing policy actual path-cost ledger changed")
            image = np.asarray(result["image"], np.float64)
            if image.shape != (64,) or not np.isfinite(image).all():
                raise AssertionError("Invalid actual whole-policy image")
            target = np.asarray(data["target"][row], np.float64)
            weight = 1.0 + 3.0 * target
            weight /= weight.sum()
            quality = float((result["token"] == int(data["label"][row])) * (1.0 - np.sum(weight * (image - target) ** 2)))
            net = quality - protocol["objective"]["fee_per_selected_dense_mac"] * result["macs"]
            moment = math.exp(-protocol["objective"]["eta"] * net)
            chosen_weight = next(item["weight"] for item in solution["weights"] if item["name"] == selected)
            trace = {"audit_index": counters["audit_rows"], "pool": solution["pool"], "pool_index": group,
                     "budget_index": budget_index, "budget": solution["budget"], "input_id": int(data["id"][row]),
                     "selected_policy_weight": chosen_weight, "selection": selection,
                     "route": result["route"], "token": result["token"], "macs": result["macs"],
                     "quality": quality, "net": net, "moment": moment, "image_identity": identity(image),
                     "component_path_probability_float": result["path_probability"],
                     "extended_mixture_path_probability_float": float(unpacked(chosen_weight)) * result["path_probability"],
                     "model_choice_calls": generator.calls, "actual_policy_trace": result["trace"],
                     "path_exceeds_expected_budget": bool(Fraction(result["macs"]) > unpacked(solution["budget"])),
                     "targets_used_only_for_offline_score_after_rollout": True}
            with image_stream.open("ab") as handle:
                handle.write(np.ascontiguousarray(image, dtype="<f8").tobytes())
            append_json(output / "AUDIT_TRACES.jsonl", trace)
            values = {"input_id": int(data["id"][row]), "pool_index": group, "budget_index": budget_index,
                      "candidate_index": names.index(selected), "token": result["token"], "macs": result["macs"],
                      "quality": quality, "net": net, "moment": moment,
                      "selector_bits": selection["selector_random_bit_requests"],
                      "selector_rejections": selection["selector_integer_rejections"],
                      "model_choice_calls": generator.calls, "image": image.copy()}
            for key, value in values.items():
                rows[key].append(value)
            counters["audit_rows"] += 1
            counters["audit_paths_above_expected_budget"] += int(trace["path_exceeds_expected_budget"])
            counters["selector_bits"] += selection["selector_random_bit_requests"]
            counters["selector_integer_rejections"] += selection["selector_integer_rejections"]
            counters["selector_wall_seconds"] += selection["selector_wall_seconds"]
            counters["selected_policy_dispatch_wall_seconds"] += selection["selected_policy_dispatch_wall_seconds"]
    arrays = {key: np.asarray(values, np.float64 if key in ("quality", "net", "moment", "image") else np.int64)
              for key, values in rows.items()}
    if image_stream.stat().st_size != counters["audit_rows"] * 512:
        raise AssertionError("Incremental completed-image stream does not match the trace count")
    with (output / "AUDIT_OUTPUTS.npz").open("xb") as handle:
        np.savez_compressed(handle, **arrays)
    return {"rows": counters["audit_rows"], "maximum_actual_path_macs": int(arrays["macs"].max()),
            "mean_realized_path_macs": float(arrays["macs"].mean()),
            "cost_scope": "Finite execution audit across fixed grid/pools; realized mean is not the LP expected-cost guarantee"}


def run(args):
    started, cpu_started = time.monotonic(), time.process_time()
    args.output.mkdir(parents=True, exist_ok=False)
    phase, sources, solutions, bindings = "source_identity", {}, [], {}
    counters = {"audit_rows": 0, "audit_paths_above_expected_budget": 0, "selector_bits": 0,
                "selector_integer_rejections": 0, "selector_wall_seconds": 0.0, "selected_policy_dispatch_wall_seconds": 0.0}
    try:
        source = Path(__file__).parent
        sources = {name: sha(source / name) for name in ("portfolio_method.py", "run_training_portfolio.py", "PROTOCOL.json")}
        protocol = json.loads((source / "PROTOCOL.json").read_text())
        if (len(protocol["candidates"]) != 9 or len(protocol["pools"]) != 4 or len(protocol["budget_grid"]) != 39
                or protocol["objective"]["eta"] != 2.0 or protocol["objective"]["fee_per_selected_dense_mac"] != 5e-6):
            raise ValueError("Registered finite portfolio design changed")
        phase = "load_original_training_and_frozen_laws"
        data, coefficients, bindings, training_identities = load_fixed_inputs(args, protocol)
        serialized = {name: {"moment": packed(value["moment"]), "expected_compute": packed(value["compute"]),
                             "maximum_archived_mass_error": value["maximum_archived_mass_error"], "source": value["source"]}
                      for name, value in coefficients.items()}
        write_json(args.output / "COEFFICIENTS.json", {"coefficients": serialized, "training_array_identities": training_identities,
                   "population": "Original1078 rows only", "coefficient_arithmetic": "Exact means of stored F64 row values"})
        phase = "solve_fixed_budget_grid"
        solutions = solve_registered_grid(protocol, coefficients, args.output)
        write_json(args.output / "SOLUTIONS.json", solutions)
        phase = "load_resident_frozen_pool"
        pool, execution, model, residency = load_resident_pool(args, protocol)
        phase = "whole_policy_original_training_dispatch_audit"
        audit = audit_registered_dispatch(protocol, data, solutions, pool, execution, model, args.output, counters)
        phase = "final_source_input_identity"
        for path, expected in bindings.items():
            if sha(path) != expected:
                raise AssertionError("Frozen source/input changed during execution: " + path)
        if {name: sha(source / name) for name in sources} != sources:
            raise AssertionError("Scientific source changed during execution")
        phase = "study_summary"
        feasible = [item for item in solutions if item["status"] == "optimal"]
        summary = {"schema": "hepta.ndu.expected-compute-portfolio.study.v1", "created_utc": datetime.now(timezone.utc).isoformat(),
                   "source_sha256": sources, "frozen_input_sha256": bindings, "training_array_identities": training_identities,
                   "candidate_count": 9, "pool_count": 4, "budget_count": 39, "completed_solutions": len(solutions),
                   "infeasible_solutions": len(solutions) - len(feasible),
                   "two_policy_solutions": sum(item["support_size"] == 2 for item in feasible),
                   "nonbinding_solutions": sum(not item["budget_is_active"] for item in feasible),
                   "all_finite_coefficient_primal_dual_gaps_zero": all(unpacked(item["optimality_proof"]["primal_dual_gap"]) == 0 for item in feasible),
                   "resident_pool": residency, "execution_audit": audit, "selector_and_dispatch_work": counters,
                   "wall_seconds_before_summary_write": time.monotonic() - started,
                   "process_cpu_seconds_before_summary_write": time.process_time() - cpu_started,
                   "max_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                   "environment": {"python": platform.python_version(), "numpy": np.__version__, "platform": platform.platform()},
                   "new_evaluation_data_read": False, "candidate_weights_changed": False, "frozen_21_family_changed": False,
                   "scope": "Fixed original-training coefficient LP; resident whole-policy execution audit. No population, total-runtime-cost or global-network guarantee."}
        write_json(args.output / "STUDY_SUMMARY.json", summary)
        phase = "manifest"
        write_json(args.output / "FILE_MANIFEST.json", {path.name: {"bytes": path.stat().st_size, "sha256": sha(path)}
                   for path in sorted(args.output.iterdir()) if path.is_file()})
        print(json.dumps({"solutions": len(solutions), "infeasible": summary["infeasible_solutions"],
                          "two_policy_solutions": summary["two_policy_solutions"], "audit_rows": counters["audit_rows"]}), flush=True)
    except BaseException as error:
        write_json(args.output / "FAILED_RUN.json", {"phase": phase, "error_type": type(error).__name__, "error": str(error),
                   "source_sha256": sources, "completed_solution_list_length": len(solutions), "audit_progress": counters,
                   "incremental_solutions_traces_and_image_stream_preserved": True, "new_evaluation_data_read": False})
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--collections", type=Path, required=True)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--numpy-model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())
