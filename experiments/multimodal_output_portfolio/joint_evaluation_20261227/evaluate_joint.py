"""Source-bound R3 candidate qualification and joint finite-benchmark evaluation."""

import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import resource
import sys
import time
from types import SimpleNamespace

for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_name] = "1"

import numpy as np

import scalar_reference as reference

STRATEGIES = ("joint_moment", "joint_expected_net", "initial_soft", "original_RN_dynamic_F32")
SOFT = STRATEGIES[:3]
ROUTES = ("STOP", "T", "TI", "I", "IT")


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def own_bindings():
    return {name: digest(Path(__file__).with_name(name)) for name in
            ("evaluate_joint.py", "scalar_reference.py", "SOURCE_PINS.json")}


def load_context(args):
    pins = json.loads(Path(__file__).with_name("SOURCE_PINS.json").read_text())
    for root, names in ((args.r2_source, pins["r2_sources"]), (args.joint_source, pins["joint_sources"])):
        for name, expected in names.items():
            if digest(root / name) != expected:
                raise ValueError("Frozen source mismatch: " + name)
    if digest(Path(reference.__file__)) != pins["scalar_reference_sha256"]:
        raise ValueError("Independent scalar-reference identity mismatch")
    spec = importlib.util.spec_from_file_location("generator_adapter", args.r2_source / "generator_adapter.py")
    adapter = importlib.util.module_from_spec(spec)
    sys.modules["generator_adapter"] = adapter
    spec.loader.exec_module(adapter)
    r2 = adapter.module_from_path(args.r2_source / "run_experiment.py", "r2_runner")
    adapter.module_from_path(args.joint_source / "reverse_array.py", "reverse_array")
    joint = adapter.module_from_path(args.joint_source / "joint_model.py", "joint_model")
    execution = adapter.module_from_path(args.joint_source / "execution.py", "execution")
    protocol = json.loads((args.r2_source / "PROTOCOL.json").read_text())
    joint_protocol = json.loads((args.joint_source / "PROTOCOL.json").read_text())
    model = adapter.FrozenDigits(args.input_root, args.legacy_source, args.seed, protocol)
    return SimpleNamespace(adapter=adapter, r2=r2, joint=joint, execution=execution,
                           protocol=protocol, joint_protocol=joint_protocol, model=model, pins=pins)


def load_candidates(args, context):
    seal_path = args.candidate_dir / "CANDIDATE_SEAL.json"
    seal = json.loads(seal_path.read_text())
    if seal["seed"] != args.seed or seal["source_sha256"] != context.pins["joint_sources"]:
        raise ValueError("Joint candidate source/seed binding mismatch")
    if seal["margin"] != float(context.model.incumbent["margin"]):
        raise ValueError("Joint policy margin differs from the archived margin")
    if set(seal["candidate_files"]) != set(SOFT):
        raise ValueError("Joint candidate set differs from preregistration")
    candidates = {}
    for name in SOFT:
        path = args.candidate_dir / (name + ".npz")
        if digest(path) != seal["candidate_files"][name]:
            raise ValueError("Joint candidate coefficient identity changed")
        candidates[name] = context.adapter.read_npz(path)
        context.joint.parameter_nodes(candidates[name], False)
    initial = context.joint.initial_parameters(context.model.weights, context.model.incumbent)
    if any(not np.array_equal(candidates["initial_soft"][key], value) for key, value in initial.items()):
        raise ValueError("F64 initial comparator is not the exact registered conversion")
    train = context.model.training_data()
    expected = {key: context.adapter.array_identity(value) for key, value in train.items()}
    if seal["training_array_identities"] != expected:
        raise ValueError("Joint fit used a different training population")
    return candidates, seal, train


def qualify_candidates(args, context, candidates, seal, data):
    started = time.monotonic()
    x, target, label = data["x"][:4], data["target"][:4], data["label"][:4]
    records = {}
    for name, parameters in candidates.items():
        graph = context.joint.forward_graph(context.joint.parameter_nodes(parameters, False), x, seal["margin"])
        law = context.joint.terminal_law(graph)
        quality = context.joint.offline_quality(graph, target, label)
        totals = context.joint.batch_objective(parameters, x, target, label, seal["margin"], derivatives=False)[2]
        errors = {key: 0.0 for key in ("law", "quality", "moment", "mass", "actual_probability", "actual_pixels")}
        count, macs = 0, 0
        for row in range(4):
            scalar, expected = reference.scalar_tree(parameters, x[row], target[row], label[row],
                                                       seal["margin"], context.model.model)
            errors["mass"] = max(errors["mass"], abs(expected["mass"] - 1))
            errors["moment"] = max(errors["moment"], abs(totals["moment"][row] - expected["moment"]))
            for route, leaves in scalar.items():
                errors["law"] = max(errors["law"], float(np.max(np.abs(
                    law[route].value[row].ravel() - np.array([item[0] for item in leaves])))))
                errors["quality"] = max(errors["quality"], float(np.max(np.abs(
                    quality[route].value[row].ravel() - np.array([item[1] for item in leaves])))))
                for probability, _, image, initial, final in leaves:
                    choices = {"STOP": [initial, 0], "T": [initial, 1, final, 0],
                               "TI": [initial, 1, final, 1], "I": [initial, 2, 0],
                               "IT": [initial, 2, 1, final]}[route]
                    forced = reference.ForcedChoices(choices)
                    actual = context.execution.rollout(parameters, x[row], seal["margin"], forced, context.model.model)
                    if (forced.sequence or actual["route"] != route or actual["token"] != final
                            or actual["macs"] != context.joint.COSTS[route] or actual["macs"] > 18000):
                        raise AssertionError("Joint final-candidate path/cost qualification mismatch")
                    errors["actual_probability"] = max(errors["actual_probability"], abs(actual["path_probability"] - probability))
                    errors["actual_pixels"] = max(errors["actual_pixels"], float(np.max(np.abs(actual["image"] - image))))
                    count += 1
                    macs += actual["macs"]
        records[name] = {"maximum_absolute_errors": errors, "forced_actual_paths": count,
                         "forced_actual_linear_macs": macs, "passed": max(errors.values()) < 2e-12}
    f32 = [context.model.qualification.qualify_policy(
        context.model.model, context.model.weights, x[row], target[row], label[row], context.model.incumbent)
           for row in range(4)]
    receipt = {"schema": "hepta.ndu.joint-final-candidate-qualification.v1",
               "passed": all(record["passed"] for record in records.values()), "seed": args.seed,
               "training_positions": [0, 1, 2, 3], "training_ids": data["id"][:4],
               "candidate_seal_sha256": digest(args.candidate_dir / "CANDIDATE_SEAL.json"),
               "candidate_files": seal["candidate_files"], "joint_source_sha256": context.pins["joint_sources"],
               "evaluation_source_sha256": own_bindings(), "soft_candidates": records,
               "original_F32_RN": f32, "wall_seconds": time.monotonic() - started,
               "new_dataset_parsed": False,
               "scope": "Final three F64 candidates, original train first4, all320 branches; scalar/matrix equality at 2e-12 tolerance. Original F32 baseline pixel/PMF equality is bitwise."}
    context.adapter.write_json(args.output / "CANDIDATE_PATH_QUALIFICATION.json", receipt)
    if not receipt["passed"]:
        raise AssertionError("Joint final-candidate numerical qualification failed")
    return receipt


def publication_gate(args, context, seal=None):
    r2_args = SimpleNamespace(publication_record=args.publication_record,
                              protocol=args.r2_source / "PROTOCOL.json", method=args.r2_method,
                              candidate_file=None, seed=args.seed)
    gate = context.r2.verify_publication(r2_args, context.protocol)
    if gate["conditional_iid_family"]["comparison_count"] != 21 or gate["conditional_iid_family"]["alpha"] != 0.05:
        raise ValueError("R2/R3 combined comparison family must remain 21 at alpha .05")
    if gate.get("joint_evaluation_source_sha256") != own_bindings():
        raise ValueError("Joint evaluation source was not frozen in the publication record")
    joint = gate.get("joint_training_publication", {})
    if joint.get("source_commit") != context.pins["joint_training_commit"]:
        raise ValueError("Joint training source commit changed")
    if not re.fullmatch(r"[0-9a-f]{40}", joint.get("candidate_commit", "")):
        raise ValueError("Joint candidates need an immutable published commit")
    if joint.get("source_sha256") != context.pins["joint_sources"] or joint.get("all_candidates_qualified") is not True:
        raise ValueError("Joint sources or complete candidate qualification not sealed")
    for key in ("candidate_seals", "candidate_files", "qualification_files"):
        if set(joint.get(key, {})) != {"1103", "2207", "3301"}:
            raise ValueError("Joint publication must bind all three checkpoint tasks")
    if seal is not None:
        seed = str(args.seed)
        if joint["candidate_seals"][seed] != digest(args.candidate_dir / "CANDIDATE_SEAL.json"):
            raise ValueError("Published joint candidate seal changed")
        if joint["candidate_files"][seed] != seal["candidate_files"]:
            raise ValueError("Published joint coefficient identities changed")
        if args.qualification_file is None or joint["qualification_files"][seed] != digest(args.qualification_file):
            raise ValueError("Final-candidate path qualification must be published before evaluation")
        qualification = json.loads(args.qualification_file.read_text())
        if (qualification.get("passed") is not True or qualification["candidate_files"] != seal["candidate_files"]
                or qualification["evaluation_source_sha256"] != own_bindings()):
            raise ValueError("Final-candidate qualification has a different source or parameter scope")
    return gate


class SamplingRecorder:
    def __init__(self, rng):
        self.rng = rng
        self.events = []

    def choice(self, count, p):
        value = int(self.rng.choice(count, p=p))
        self.events.append((int(count), value, float(p[value])))
        return value


def exact_batch(context, candidates, margin, x, target, label):
    rows = []
    for name in SOFT:
        _, _, totals = context.joint.batch_objective(candidates[name], x, target, label, margin, derivatives=False)
        graph = context.joint.forward_graph(context.joint.parameter_nodes(candidates[name], False), x, margin)
        law = context.joint.terminal_law(graph)
        route_mass = np.stack([law[route].value.reshape(len(x), -1).sum(-1) for route in ROUTES], axis=-1)
        rows.append({"moment": totals["moment"], "conditional_ce": -np.log(totals["moment"]) / 2.0,
                     "quality": totals["quality"], "utility": totals["net"], "macs": totals["macs"],
                     "route_mass": route_mass})
    tree = context.model.forward_tree(x)
    rewards = context.model.offline_rewards(tree, target, label)
    rows.append(context.model.canonical.score(tree, rewards, policy=context.model.incumbent))
    return {key: np.stack([row[key] for row in rows]) for key in rows[0]}


def actual_batch(context, candidates, margin, observed_inputs, original_ids, dataset_code, seed):
    """Target-blind actual forward execution; labels and clean targets are absent."""
    shape = (4, len(observed_inputs))
    outputs = {"token": np.empty(shape, np.int8), "image": np.empty(shape + (64,), np.float64),
               "route": np.empty(shape, np.int8), "macs": np.empty(shape, np.int32),
               "path_probability": np.empty(shape, np.float64), "trace_length": np.empty(shape, np.int8),
               "trace_token": np.full(shape + (2,), -1, np.int8),
               "trace_action": np.full(shape + (2,), -1, np.int8),
               "trace_spent_before": np.zeros(shape + (2,), np.int32),
               "trace_controller_macs": np.zeros(shape + (2,), np.int16),
               "trace_scores": np.zeros(shape + (2, 2)),
               "trace_score_count": np.zeros(shape + (2,), np.int8),
               "trace_action_probabilities": np.zeros(shape + (2, 3)),
               "trace_action_probability_count": np.zeros(shape + (2,), np.int8),
               "sampling_count": np.zeros(shape, np.int8),
               "sampling_categories": np.zeros(shape + (4,), np.int8),
               "sampling_choice": np.full(shape + (4,), -1, np.int8),
               "sampling_chosen_probability": np.zeros(shape + (4,))}
    for strategy, name in enumerate(STRATEGIES):
        for row, (x, original_id) in enumerate(zip(observed_inputs, original_ids)):
            rng = SamplingRecorder(np.random.default_rng(np.random.SeedSequence(
                [2026122705, dataset_code, seed, int(original_id)])))
            if name in SOFT:
                actual = context.execution.rollout(candidates[name], x, margin, rng, context.model.model)
            else:
                actual = context.model.model.rollout(context.model.weights, x, context.model.incumbent, rng)
            route = actual["route"] or "STOP"
            index = (strategy, row)
            for key in ("token", "image", "macs"):
                outputs[key][index] = actual[key]
            outputs["route"][index] = ROUTES.index(route)
            outputs["trace_length"][index] = len(actual["trace"])
            probability = math.prod(event[2] for event in rng.events)
            if name in SOFT and abs(actual["path_probability"] - probability) > 2e-12:
                raise AssertionError("Actual path probability disagrees with sampling events")
            outputs["path_probability"][index] = probability
            outputs["sampling_count"][index] = len(rng.events)
            if len(rng.events) > 4:
                raise AssertionError("Unexpected number of actual sampling calls")
            for event_index, event in enumerate(rng.events):
                outputs["sampling_categories"][index + (event_index,)] = event[0]
                outputs["sampling_choice"][index + (event_index,)] = event[1]
                outputs["sampling_chosen_probability"][index + (event_index,)] = event[2]
            for step, trace in enumerate(actual["trace"]):
                entry = index + (step,)
                for key in ("token", "spent_before", "controller_macs"):
                    outputs["trace_" + key][entry] = trace[key]
                outputs["trace_action"][entry] = ("STOP", "T", "I").index(trace["action"])
                count = len(trace["scores"])
                outputs["trace_score_count"][entry] = count
                outputs["trace_scores"][entry][:count] = trace["scores"]
                probabilities = trace.get("action_probabilities", [])
                outputs["trace_action_probability_count"][entry] = len(probabilities)
                outputs["trace_action_probabilities"][entry][:len(probabilities)] = probabilities
    if outputs["macs"].max() > 18000 or not np.isfinite(outputs["image"]).all():
        raise AssertionError("Actual forward output violates the finite-image or budget contract")
    return outputs


def score_actual(context, outputs, target, label):
    quality = np.empty(outputs["token"].shape)
    for strategy, row in np.ndindex(quality.shape):
        quality[strategy, row] = context.model.qualification.realized_quality(
            {"token": outputs["token"][strategy, row], "image": outputs["image"][strategy, row]},
            target[row], label[row])
    return {"quality": quality, "utility": quality - 5e-6 * outputs["macs"]}


def actual_work(outputs):
    report = {}
    for index, name in enumerate(STRATEGIES):
        routes = outputs["route"][index]
        text = np.isin(routes, [1, 2, 4])
        image = np.isin(routes, [2, 3, 4])
        child = routes != 0
        expected = 5792 + 200 + 3200 * text + 4928 * image + 100 * child
        if not np.array_equal(expected, outputs["macs"][index]):
            raise AssertionError("Actual selected-path MACs disagree with independent route ledger")
        draws = outputs["sampling_count"][index]
        expected_draws = (2 + child + text) if name in SOFT else (1 + text.astype(int))
        if not np.array_equal(draws, expected_draws):
            raise AssertionError("Actual sampling counts disagree with selected route")
        n = len(routes)
        report[name] = {
            "rollouts": n, "generator_base_linear_macs": 5792 * n,
            "selected_text_refiner_linear_macs": int(text.sum()) * 3200,
            "selected_image_refiner_linear_macs": int(image.sum()) * 4928,
            "controller_linear_macs": 200 * n + 100 * int(child.sum()),
            "actual_selected_linear_macs": int(outputs["macs"][index].sum()),
            "sampling_calls": int(draws.sum()), "token_sampling_calls": n + int(text.sum()),
            "controller_action_sampling_calls": n + int(child.sum()) if name in SOFT else 0,
            "extra_controller_softmax_vectors_length3": n if name in SOFT else 0,
            "extra_controller_sigmoid_scalars": int(child.sum()) if name in SOFT else 0,
            "generator_tanh_elements": 48 * n + 32 * int(text.sum() + image.sum()),
            "generator_image_sigmoid_elements": 64 * int((outputs["trace_length"][index] + 1).sum()),
            "token_softmax_vectors_length10": n + int(outputs["trace_length"][index].sum() + text.sum()),
            "scope": "Selected actual forward counts. Nonlinear/sampling counts are separate from linear MACs; not energy or a hardware-independent timing model."}
    return report


def evaluate(args, context, candidates, seal):
    started, cpu_started = time.monotonic(), time.process_time()
    gate = publication_gate(args, context, seal)
    code = context.protocol["inference_contract"]["dataset_codes"][args.dataset]
    if args.dataset == "mnist_test":
        if args.expected_data_identity is None:
            raise ValueError("R3 requires the shared prepared-data identity")
        expected = json.loads(args.expected_data_identity.read_text())
        data, identity = context.adapter.mnist_test_from_verified_files(args.mnist_dir, context.protocol)
        if "identity" in expected:
            expected = expected["identity"]
        if identity["arrays"] != expected["arrays"]:
            raise ValueError("R2/R3 observed input, target, label, ID or noise-sigma bytes differ")
        identity["shared_five_array_identities_verified"] = True
        identity["shared_data_identity_file_sha256"] = digest(args.expected_data_identity)
        first, last = args.row_start, args.row_stop or 10000
        boundaries = context.protocol["execution"]["shard_boundaries"]
        if (first, last) != (0, 10000) and (first not in boundaries[:-1] or last != first + 1000):
            raise ValueError("Only registered full data or 1000-row shards are allowed")
    else:
        if args.row_start or args.row_stop is not None:
            raise ValueError("Historical replay must retain its entire population")
        data = context.r2.old_dataset(context.model.root, args.dataset)
        identity = {"historical_reanalysis": True,
                    "arrays": {name: context.adapter.array_identity(value) for name, value in data.items()}}
        first, last = 0, len(data["id"])
    context.adapter.write_json(args.output / "DATA_IDENTITY.json", identity)
    data = {name: value[first:last] for name, value in data.items()}
    exact_chunks, actual_chunks, actual_seconds = [], [], 0.0
    for start in range(0, len(data["id"]), 32):
        stop = min(start + 32, len(data["id"]))
        exact_chunks.append(exact_batch(context, candidates, seal["margin"], data["x"][start:stop],
                                       data["target"][start:stop], data["label"][start:stop]))
        begin = time.monotonic()
        actual = actual_batch(context, candidates, seal["margin"], data["x"][start:stop],
                              data["id"][start:stop], code, args.seed)
        actual_seconds += time.monotonic() - begin
        actual.update(score_actual(context, actual, data["target"][start:stop], data["label"][start:stop]))
        actual_chunks.append(actual)
    exact = {key: np.concatenate([part[key] for part in exact_chunks], axis=1) for key in exact_chunks[0]}
    actual = {key: np.concatenate([part[key] for part in actual_chunks], axis=1) for key in actual_chunks[0]}
    return save_evaluation(args, context, seal, data, exact, actual, gate, actual_seconds,
                           time.monotonic() - started, time.process_time() - cpu_started)


def save_evaluation(args, context, seal, data, exact, actual, gate, actual_seconds, wall, cpu):
    serialization_started, serialization_cpu = time.monotonic(), time.process_time()
    np.savez_compressed(args.output / "JOINT_LAW.npz", id=data["id"], names=np.array(STRATEGIES), **exact)
    np.savez_compressed(args.output / "ACTUAL_OUTPUTS.npz", id=data["id"], names=np.array(STRATEGIES), **actual)
    n = len(data["id"])
    summary = {"schema": "hepta.ndu.joint-evaluation.v1", "dataset": args.dataset,
               "seed": args.seed, "rows": n, "strategies": list(STRATEGIES),
               "exact": {name: context.r2.summarize({key: value[index] for key, value in exact.items()})
                         for index, name in enumerate(STRATEGIES)},
               "actual": {name: {"mean_quality": float(actual["quality"][index].mean()),
                                   "mean_net_utility": float(actual["utility"][index].mean()),
                                   "mean_linear_macs": float(actual["macs"][index].mean())}
                          for index, name in enumerate(STRATEGIES)},
               "actual_work": actual_work(actual), "actual_execution_wall_seconds": actual_seconds,
               "compute_wall_seconds": wall, "compute_process_cpu_seconds": cpu,
               "array_serialization_wall_seconds": time.monotonic() - serialization_started,
               "array_serialization_cpu_seconds": time.process_time() - serialization_cpu,
               "maximum_actual_path_macs": int(actual["macs"].max()),
               "max_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               "environment": context.r2.environment(), "source_sha256": own_bindings(),
               "joint_source_sha256": context.pins["joint_sources"],
               "candidate_files": seal["candidate_files"],
               "publication_record_sha256": digest(args.publication_record),
               "conditional_iid_family": gate["conditional_iid_family"],
               "numeric_profiles": {name: "F64 stochastic soft controller" if name in SOFT else "Original F32 generator, F64 hard controller" for name in STRATEGIES},
               "actual_image_storage": "All images stored as float64; the original F32 values are exactly cast, not a claim of F64 generator arithmetic.",
               "offline_work": {"soft_graph_passes": 6 * math.ceil(n / 32),
                                "soft_generator_linear_macs": 6 * n * (5792 + 20 * 3200 + 10 * 4928),
                                "soft_controller_linear_macs": 6 * n * 13000,
                                "F32_canonical_work": context.model.canonical.WORK.copy(),
                                "scope": "Three soft models each use one complete objective pass and one route-mass pass. Partial linear MAC ledger excludes quality, reductions, exp/log, memory and I/O."},
               "interpretation": "Complete finite-benchmark generator law in the registered numeric profiles; separate stochastic actual executions; no global optimality, writer-independent generalization, or training-speed claim."}
    context.adapter.write_json(args.output / "JOINT_SUMMARY.json", summary)
    context.r2.finish_manifest(args.output, summary)
    return summary


def aggregate(args, context):
    gate = publication_gate(args, context)
    groups = {seed: [] for seed in (1103, 2207, 3301)}
    expected_rows = {"mnist_test": 10000, "historical_validation": 359,
                     "historical_test": 360, "historical_confirmation": 3823}[args.dataset]
    for directory in args.evaluation_dir:
        manifest = json.loads((directory / "FILE_MANIFEST.json").read_text())
        for name in ("JOINT_LAW.npz", "JOINT_SUMMARY.json"):
            if digest(directory / name) != manifest["files"][name]["sha256"]:
                raise ValueError("Joint evaluation artifact identity changed")
        summary = json.loads((directory / "JOINT_SUMMARY.json").read_text())
        if (summary["dataset"] != args.dataset or summary["source_sha256"] != own_bindings()
                or summary["publication_record_sha256"] != digest(args.publication_record)):
            raise ValueError("Mixed joint evaluation/source/publication identities")
        law = context.adapter.read_npz(directory / "JOINT_LAW.npz")
        if law["names"].tolist() != list(STRATEGIES):
            raise ValueError("Joint model order changed")
        groups[summary["seed"]].append(law)
    all_moments, ids = [], None
    for seed, pieces in groups.items():
        if not pieces:
            raise ValueError("Missing predeclared checkpoint evaluation: " + str(seed))
        current = np.concatenate([piece["id"] for piece in pieces])
        order = current.argsort()
        current = current[order]
        if len(current) != expected_rows or len(np.unique(current)) != expected_rows:
            raise ValueError("Missing or duplicated joint evaluation rows")
        if args.dataset == "mnist_test" and not np.array_equal(current, np.arange(10000)):
            raise ValueError("Joint MNIST row identities changed")
        if ids is not None and not np.array_equal(ids, current):
            raise ValueError("Joint checkpoint evaluation populations differ")
        ids = current
        all_moments.append(np.concatenate([piece["moment"] for piece in pieces], axis=1)[:, order])
    moments = np.stack(all_moments)
    ce = -np.log(moments.mean(-1)) / 2.0
    code = context.protocol["inference_contract"]["dataset_codes"][args.dataset]
    rng = np.random.default_rng(np.random.SeedSequence([2026122703, code]))
    bootstrap = np.empty((1000, 3))
    for draw in range(1000):
        rows = rng.integers(0, len(ids), len(ids))
        selected = -np.log(moments[:, :, rows].mean(-1)) / 2.0
        bootstrap[draw] = [(selected[:, 0] - selected[:, other]).mean() for other in (1, 2, 3)]
    value_range = math.exp(2 * 5e-6 * 14220) - math.exp(-2 * (1 - 5e-6 * 5992))
    radius = value_range * math.sqrt(2 * math.log(21 / 0.05) / len(ids))
    contrasts = {}
    for column, other in enumerate((1, 2, 3)):
        difference = ce[:, 0] - ce[:, other]
        upper = (moments[:, 0] - moments[:, other]).mean(-1) + radius
        contrasts["joint_moment_minus_" + STRATEGIES[other]] = {
            "per_checkpoint_ce_difference": difference,
            "mean_fixed_checkpoint_ce_difference": difference.mean(),
            "descriptive_paired_row_bootstrap_percentile95": np.quantile(bootstrap[:, column], [0.025, 0.975]),
            "conditional_iid_moment_difference_upper_bound": upper,
            "conditional_iid_improvement_bound_negative": upper < 0,
            "iid_assumption_established": False}
    result = {"dataset": args.dataset, "rows_per_checkpoint": len(ids), "checkpoint_seeds": list(groups),
              "strategies": list(STRATEGIES), "exact_benchmark_ce": ce, "contrasts": contrasts,
              "conditional_iid_family": gate["conditional_iid_family"], "source_sha256": own_bindings(),
              "interpretation": "Complete finite benchmark. Bootstrap intervals are descriptive, not simultaneous coverage. Hoeffding calculations assume IID rows and the declared bounded quality; handwriting writer independence is not established."}
    context.adapter.write_json(args.output / "JOINT_AGGREGATE.json", result)
    np.savez_compressed(args.output / "JOINT_AGGREGATE_ARRAYS.npz", ids=ids, moments=moments, bootstrap=bootstrap)
    context.r2.finish_manifest(args.output, result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("qualify", "evaluate", "aggregate"), required=True)
    parser.add_argument("--r2-source", type=Path, required=True)
    parser.add_argument("--r2-method", type=Path, required=True)
    parser.add_argument("--joint-source", type=Path, required=True)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--legacy-source", type=Path, required=True)
    parser.add_argument("--candidate-dir", type=Path)
    parser.add_argument("--qualification-file", type=Path)
    parser.add_argument("--publication-record", type=Path)
    parser.add_argument("--mnist-dir", type=Path)
    parser.add_argument("--expected-data-identity", type=Path)
    parser.add_argument("--seed", type=int, choices=(1103, 2207, 3301), default=1103)
    parser.add_argument("--dataset", choices=("mnist_test", "historical_validation", "historical_test", "historical_confirmation"), default="mnist_test")
    parser.add_argument("--row-start", type=int, default=0)
    parser.add_argument("--row-stop", type=int)
    parser.add_argument("--evaluation-dir", type=Path, action="append", default=[])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    context = load_context(args)
    args.output.mkdir(parents=True, exist_ok=False)
    if args.phase == "aggregate":
        result = aggregate(args, context)
    else:
        if args.candidate_dir is None:
            parser.error("qualify/evaluate requires --candidate-dir")
        candidates, seal, train = load_candidates(args, context)
        if args.phase == "qualify":
            result = qualify_candidates(args, context, candidates, seal, train)
            context.r2.finish_manifest(args.output, result)
        else:
            result = evaluate(args, context, candidates, seal)
    print(json.dumps({"phase": args.phase, "seed": args.seed, "output": str(args.output),
                      "completed": True, "source_sha256": own_bindings()}), flush=True)
    return result


if __name__ == "__main__":
    main()
