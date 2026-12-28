"""Train/seal first, then evaluate the real frozen two-output generator."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import resource
import time

for _variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_variable] = "1"

import numpy as np
import scipy

import generator_adapter as adapter


def train(args, protocol, model, output):
    started, cpu_started = time.monotonic(), time.process_time()
    method = adapter.module_from_path(args.method, "root_moment_method",
                                      protocol["fitting"]["method_sha256"])
    data = model.training_data()
    qualification = {"static_routes": model.qualify(data),
                     "original_RN_dynamic": model.qualify(data, model.incumbent)}
    tree = model.forward_tree(data["x"])
    rewards = model.offline_rewards(tree, data["target"], data["label"])
    numerical = frozen_head_arithmetic(method, model, tree, rewards)
    adapter.write_json(output / "FROZEN_HEAD_ARITHMETIC.json", numerical)
    if numerical["decision_mismatches"]:
        raise AssertionError("Vectorized frozen-head decisions differ from actual rollout")
    metrics = {"original_RN_dynamic": model.canonical.score(tree, rewards, policy=model.incumbent)}
    candidates, histories = {}, {}
    fitting = protocol["fitting"]
    for name in ("direct_root_only", "direct_all_heads"):
        stage_started, stage_cpu = time.monotonic(), time.process_time()
        result = method.fit_direct_moment(
            tree, rewards, model.incumbent,
            eta=protocol["objective"]["eta"], fee=protocol["objective"]["fee_per_linear_mac"],
            temperature_schedule=tuple(fitting["temperature_schedule"]),
            maxiter=fitting["maxiter_per_temperature"], l2_anchor=fitting["l2_anchor"],
            trainable=tuple(fitting["configurations"][name]["trainable"]),
            hard_objective=lambda p: model.canonical.score(tree, rewards, policy=p)["moment"].mean())
        candidates[name] = adapter.prepare_policy(result.pop("policy"))
        result["wall_seconds"] = time.monotonic() - stage_started
        result["process_cpu_seconds"] = time.process_time() - stage_cpu
        histories[name] = result
        qualification[name] = model.qualify(data, candidates[name])
        metrics[name] = model.canonical.score(tree, rewards, policy=candidates[name])
        print(json.dumps({"phase": "train", "seed": model.seed, "configuration": name,
                          "training_initial_moment": result["initial_hard_moment"],
                          "training_final_moment": result["final_hard_moment"],
                          "wall_seconds": result["wall_seconds"]}), flush=True)
    add_matched(model, fitting, tree, rewards, data, candidates, histories, qualification, metrics)
    return save_training(args, model, output, data, candidates, histories, qualification,
                         metrics, time.monotonic() - started, time.process_time() - cpu_started)


def add_matched(model, fitting, tree, rewards, data, candidates, histories, qualification, metrics):
    baseline = fitting["matched_training_baseline"]
    started, cpu_started = time.monotonic(), time.process_time()
    matched = model.old_fitter.fit_candidates(
        tree, rewards, tree, rewards, width=100,
        ridges=(baseline["ridge_by_seed"][str(model.seed)],),
        margins=(baseline["margin"],), token_conditioned=True)
    if len(matched) != 1:
        raise AssertionError("Matched RN baseline unexpectedly selected among candidates")
    name = "matched_RN_joint_train"
    candidates[name] = adapter.prepare_policy(matched[0])
    qualification[name] = model.qualify(data, candidates[name])
    metrics[name] = model.canonical.score(tree, rewards, policy=candidates[name])
    histories[name] = {
        "fixed_ridge": baseline["ridge_by_seed"][str(model.seed)], "fixed_margin": baseline["margin"],
        "child_rows": len(data["id"]), "root_rows": len(data["id"]),
        "wall_seconds": time.monotonic() - started,
        "process_cpu_seconds": time.process_time() - cpu_started,
        "selection": "Single predeclared fit; no evaluation or validation selection"}


def frozen_head_arithmetic(method, model, tree, rewards):
    batch = method.prepare_batch(tree, rewards)
    scores = method._scores(batch, model.incumbent)
    details, total = {}, 0
    for head in ("root", "after_t", "after_i"):
        literal = model.canonical.head_values(model.incumbent[head], tree["features_" + head])
        vector = scores[head]
        margin = model.incumbent["margin"]
        if head == "root":
            zeros = np.zeros(literal.shape[:-1] + (1,))
            action_l = np.concatenate((zeros, literal - margin), -1).argmax(-1)
            action_v = np.concatenate((zeros, vector - margin), -1).argmax(-1)
        else:
            action_l, action_v = literal > margin, vector > margin
        count = int(np.count_nonzero(action_l != action_v))
        total += count
        details[head] = {"maximum_score_absolute_difference": float(np.max(np.abs(literal - vector))),
                         "minimum_distance_to_margin": float(np.min(np.abs(literal - margin))),
                         "decision_mismatches": count, "feature_rows": int(np.prod(literal.shape[:-1]))}
    return {"heads": details, "decision_mismatches": total,
            "scope": "All original training nodes, archived incumbent and current environment only"}


def save_training(args, model, output, data, candidates, histories, qualification, metrics, wall, cpu):
    record = {"checkpoint_seed": model.seed, "policies": candidates,
              "incumbent": model.incumbent, "old_deployment": model.old_deployment,
              "source_bindings": bindings(args), "training_ids": data["id"],
              "training_array_identities": {k: adapter.array_identity(v) for k, v in data.items()},
              "evaluation_arrays_parsed": False}
    adapter.write_json(output / "CANDIDATES.json", record)
    adapter.write_json(output / "TRAINING_HISTORY.json", histories)
    adapter.write_json(output / "ACTUAL_PATH_QUALIFICATION.json", qualification)
    names = tuple(metrics)
    np.savez_compressed(output / "TRAINING_LAWS.npz", id=data["id"], names=np.array(names),
                        **{key: np.stack([metrics[name][key] for name in names]) for key in metrics[names[0]]})
    summary = {"schema": "hepta.ndu.root-moment.candidate-seal.v2", "seed": model.seed,
               "created_utc": datetime.now(timezone.utc).isoformat(),
               "candidate_sha256": adapter.sha256(output / "CANDIDATES.json"),
               "source_bindings": bindings(args), "environment": environment(),
               "training_rows": len(data["id"]), "evaluation_arrays_parsed": False,
               "candidate_policy_names": list(candidates), "generator_weights_updated": False,
               "training": {name: summarize(value) for name, value in metrics.items()},
               "offline_enumeration_work": model.canonical.WORK.copy(),
               "wall_seconds": wall, "process_cpu_seconds": cpu,
               "max_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               "qualified_registered_training_subset_and_all_reachable_paths": True}
    adapter.write_json(output / "CANDIDATE_SEAL.json", summary)
    finish_manifest(output, summary)
    return summary


def environment():
    return {"python": platform.python_version(), "numpy": np.__version__,
            "scipy": scipy.__version__, "platform": platform.platform(),
            "blas_threads": {k: os.environ.get(k) for k in
                             ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")}}


def verify_publication(args, protocol):
    if args.publication_record is None:
        raise ValueError("Evaluation requires a source/candidate publication record")
    gate = json.loads(args.publication_record.read_text())
    for field in ("protocol_commit", "candidate_commit"):
        if not re.fullmatch(r"[0-9a-f]{40}", gate.get(field, "")):
            raise ValueError("Missing immutable Git publication identity: " + field)
    if gate.get("git_objects_confirmed") is not True or gate.get("additional_studies_ready") is not True:
        raise ValueError("All registered studies must complete their publication gate")
    if gate.get("frozen_checkpoint_seeds") != protocol["frozen_checkpoint_seeds"]:
        raise ValueError("Publication does not bind all registered checkpoints")
    if gate.get("source_bindings") != bindings(args):
        raise ValueError("Source or protocol changed after candidate publication")
    if set(gate.get("candidate_files", {})) != set(map(str, protocol["frozen_checkpoint_seeds"])):
        raise ValueError("Publication must bind all checkpoint candidate files")
    if args.candidate_file is not None:
        expected = gate["candidate_files"][str(args.seed)]["sha256"]
        if adapter.sha256(args.candidate_file) != expected:
            raise ValueError("Candidate coefficients changed after publication")
    family = gate.get("conditional_iid_family", {})
    if not (0 < float(family.get("alpha", 0)) < 1) or int(family.get("comparison_count", 0)) < 12:
        raise ValueError("Combined comparison family must be registered before evaluation")
    return gate


def old_dataset(root, name):
    if name == "historical_confirmation":
        source = adapter.read_npz(root / "confirmation_inputs.npz")
        return {"x": source["x"], "target": source["clean_target"],
                "label": source["label"], "id": source["official_tra_row_id"]}
    split = {"historical_validation": "validation", "historical_test": "test"}[name]
    visible = adapter.read_npz(root / "old_bundle/data" / (split + "_inputs.npz"))
    target = adapter.read_npz(root / "old_bundle/data" / (split + "_targets.npz"))
    if not np.array_equal(visible["id"], target["id"]):
        raise ValueError("Historical input/target IDs disagree")
    return {**visible, **target}


def evaluate(args, protocol, model, output):
    started, cpu_started = time.monotonic(), time.process_time()
    gate = verify_publication(args, protocol)
    record = json.loads(args.candidate_file.read_text())
    if record["checkpoint_seed"] != args.seed or record["source_bindings"] != bindings(args):
        raise ValueError("Candidate source or checkpoint binding mismatch")
    specs = adapter.specifications(record["policies"], model.incumbent)
    train_data = model.training_data()
    qualification = {name: model.qualify(train_data, spec["policy"])
                     for name, spec in specs if "policy" in spec}
    adapter.write_json(output / "EVALUATION_ENVIRONMENT_QUALIFICATION.json", qualification)
    if args.dataset == "mnist_test":
        data, identity = adapter.mnist_test_from_verified_files(args.mnist_dir, protocol)
        identity["duplicate_audit"] = duplicate_audit(model, data)
        first, last = args.row_start, args.row_stop or 10000
        boundaries = protocol["execution"]["shard_boundaries"]
        if (first, last) != (0, 10000) and (first not in boundaries[:-1] or last != first + 1000):
            raise ValueError("Only preregistered full dataset or contiguous 1000-row shards allowed")
    else:
        if args.row_start or args.row_stop is not None:
            raise ValueError("Historical replay uses its complete registered population")
        data = old_dataset(model.root, args.dataset)
        identity = {"historical_reanalysis": True,
                    "arrays": {name: adapter.array_identity(value) for name, value in data.items()}}
        first, last = 0, len(data["id"])
    adapter.write_json(output / "DATA_IDENTITY.json", identity)
    data = {name: value[first:last] for name, value in data.items()}
    exact_chunks, actual_chunks = [], []
    code = protocol["inference_contract"]["dataset_codes"][args.dataset]
    actual_wall = 0.0
    for start in range(0, len(data["id"]), protocol["execution"]["tree_batch_rows"]):
        stop = min(start + protocol["execution"]["tree_batch_rows"], len(data["id"]))
        tree = model.forward_tree(data["x"][start:stop])
        rewards = model.offline_rewards(tree, data["target"][start:stop], data["label"][start:stop])
        per_spec = [model.canonical.score(tree, rewards, **spec) for _, spec in specs]
        exact_chunks.append({key: np.stack([item[key] for item in per_spec]) for key in per_spec[0]})
        actual, seconds = model.execute(data["x"][start:stop], data["id"][start:stop], specs, code)
        actual_wall += seconds
        actual.update(model.score_actual(actual, data["target"][start:stop], data["label"][start:stop]))
        actual_chunks.append(actual)
    exact = {key: np.concatenate([chunk[key] for chunk in exact_chunks], axis=1) for key in exact_chunks[0]}
    actual = {key: np.concatenate([chunk[key] for chunk in actual_chunks], axis=1) for key in actual_chunks[0]}
    np.savez_compressed(output / "EVALUATION_LAW.npz", id=data["id"], names=np.array(adapter.STRATEGIES), **exact)
    np.savez_compressed(output / "ACTUAL_OUTPUTS.npz", id=data["id"], names=np.array(adapter.STRATEGIES), **actual)
    summary = {"dataset": args.dataset, "seed": args.seed, "row_start": first, "row_stop": last,
               "rows": len(data["id"]), "strategies": list(adapter.STRATEGIES),
               "exact": {name: summarize({key: value[i] for key, value in exact.items()})
                         for i, name in enumerate(adapter.STRATEGIES)},
               "actual": {name: {"mean_quality": float(actual["quality"][i].mean()),
                                   "mean_net_utility": float(actual["utility"][i].mean()),
                                   "mean_macs": float(actual["macs"][i].mean())}
                          for i, name in enumerate(adapter.STRATEGIES)},
               "old_deployment": model.old_deployment, "environment": environment(),
               "source_bindings": bindings(args), "publication_record_sha256": adapter.sha256(args.publication_record),
               "conditional_iid_family": gate["conditional_iid_family"],
               "actual_rollouts": int(actual["token"].size), "actual_selected_path_macs": int(actual["macs"].sum()),
               "maximum_actual_path_macs": int(actual["macs"].max()), "actual_execution_wall_seconds": actual_wall,
               "wall_seconds": time.monotonic() - started, "process_cpu_seconds": time.process_time() - cpu_started,
               "max_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               "offline_enumeration_work": model.canonical.WORK.copy(), "benchmark_law_exact": True}
    adapter.write_json(output / "EVALUATION_SUMMARY.json", summary)
    finish_manifest(output, summary)
    return summary


def duplicate_audit(model, new_data):
    new_hashes = {hashlib.sha256(np.ascontiguousarray(row).tobytes()).hexdigest()
                  for row in new_data["target"]}
    old = {"training": model.training_data()}
    old.update({name: old_dataset(model.root, name) for name in
                ("historical_validation", "historical_test", "historical_confirmation")})
    result = {}
    for name, data in old.items():
        found = [int(original_id) for original_id, row in zip(data["id"], data["target"])
                 if hashlib.sha256(np.ascontiguousarray(row).tobytes()).hexdigest() in new_hashes]
        result[name] = {"old_rows_matching_resized_mnist": len(found), "old_ids": found}
    return {"exact_resized_pixel_intersections": result,
            "writer_independence_established": False, "rows_removed": 0}


def bindings(args):
    paths = {"PROTOCOL.json": args.protocol, "method.py": args.method,
             "generator_adapter.py": Path(adapter.__file__), "run_experiment.py": Path(__file__)}
    return {name: adapter.sha256(path) for name, path in paths.items()}


def aggregate(args, protocol, output):
    gate = verify_publication(args, protocol)
    by_seed = {seed: [] for seed in protocol["frozen_checkpoint_seeds"]}
    for directory in args.evaluation_dir:
        manifest = json.loads((directory / "FILE_MANIFEST.json").read_text())
        for name in ("EVALUATION_SUMMARY.json", "EVALUATION_LAW.npz"):
            if adapter.sha256(directory / name) != manifest["files"][name]["sha256"]:
                raise ValueError("Evaluation artifact identity changed")
        summary = json.loads((directory / "EVALUATION_SUMMARY.json").read_text())
        if summary["dataset"] != args.dataset or summary["source_bindings"] != bindings(args):
            raise ValueError("Mixed evaluation/source identities")
        if summary["publication_record_sha256"] != adapter.sha256(args.publication_record):
            raise ValueError("Mixed publication gates")
        law = adapter.read_npz(directory / "EVALUATION_LAW.npz")
        if law["names"].tolist() != list(adapter.STRATEGIES):
            raise ValueError("Strategy order changed")
        by_seed[summary["seed"]].append(law)
    moments, ids = [], None
    expected_rows = protocol["data_roles"][{
        "mnist_test": "new_mnist_test", "historical_validation": "original_validation",
        "historical_test": "original_test", "historical_confirmation": "original_confirmation"}[args.dataset]]["rows"]
    for seed, chunks in by_seed.items():
        if not chunks:
            raise ValueError("Missing predetermined checkpoint: " + str(seed))
        row_ids = np.concatenate([chunk["id"] for chunk in chunks])
        order = np.argsort(row_ids)
        row_ids = row_ids[order]
        if len(row_ids) != expected_rows or len(np.unique(row_ids)) != expected_rows:
            raise ValueError("Incomplete/duplicate evaluation rows")
        if args.dataset == "mnist_test" and not np.array_equal(row_ids, np.arange(10000)):
            raise ValueError("MNIST row identity mismatch")
        if ids is not None and not np.array_equal(ids, row_ids):
            raise ValueError("Checkpoint evaluation populations differ")
        ids = row_ids
        moments.append(np.concatenate([chunk["moment"] for chunk in chunks], axis=1)[:, order])
    return aggregate_contrasts(args, protocol, output, gate, ids, np.stack(moments))


def aggregate_contrasts(args, protocol, output, gate, ids, moments):
    ce = -np.log(moments.mean(-1)) / 2.0
    pairs = [(a, b) for a in (0, 1) for b in (2, 3)]
    rng = np.random.default_rng(np.random.SeedSequence(
        [2026122703, protocol["inference_contract"]["dataset_codes"][args.dataset]]))
    draws = np.empty((1000, len(pairs)), np.float64)
    for index in range(len(draws)):
        rows = rng.integers(0, len(ids), size=len(ids))
        sampled = -np.log(moments[:, :, rows].mean(-1)) / 2.0
        draws[index] = [(sampled[:, a] - sampled[:, b]).mean() for a, b in pairs]
    family = gate["conditional_iid_family"]
    moment_range = math.exp(2 * 0.000005 * 14220) - math.exp(-2 * (1 - 0.000005 * 5992))
    iid_radius = moment_range * math.sqrt(2 * math.log(family["comparison_count"] / family["alpha"]) / len(ids))
    contrasts = {}
    for column, (a, b) in enumerate(pairs):
        delta = ce[:, a] - ce[:, b]
        upper = (moments[:, a] - moments[:, b]).mean(-1) + iid_radius
        contrasts[adapter.STRATEGIES[a] + "_minus_" + adapter.STRATEGIES[b]] = {
            "per_checkpoint_ce_difference": delta, "mean_fixed_checkpoint_ce_difference": delta.mean(),
            "descriptive_paired_row_bootstrap_percentile95": np.quantile(draws[:, column], [0.025, 0.975]),
            "conditional_iid_moment_difference_upper_bound": upper,
            "conditional_iid_improvement_certified": upper < 0,
            "iid_assumption_established_for_this_dataset": False}
    result = {"dataset": args.dataset, "rows_per_checkpoint": len(ids),
              "checkpoint_seeds": protocol["frozen_checkpoint_seeds"], "contrasts": contrasts,
              "exact_benchmark_ce": ce, "strategies": list(adapter.STRATEGIES),
              "conditional_iid_family": family,
              "interpretation": "Exact finite-benchmark generator-law comparisons. Row bootstrap is descriptive. Conditional IID bounds do not establish writer independence or population coverage.",
              "source_bindings": bindings(args)}
    adapter.write_json(output / "AGGREGATE.json", result)
    np.savez_compressed(output / "AGGREGATE_ARRAYS.npz", ids=ids, moments=moments, bootstrap=draws)
    finish_manifest(output, result)
    return result


def finish_manifest(output, metadata):
    files = {str(p.relative_to(output)): {"bytes": p.stat().st_size, "sha256": adapter.sha256(p)}
             for p in sorted(output.rglob("*")) if p.is_file()}
    adapter.write_json(output / "FILE_MANIFEST.json", {"metadata": metadata, "files": files})


def summarize(metrics):
    return {"global_ce": float(-np.log(metrics["moment"].mean()) / 2.0),
            "mean_moment": float(metrics["moment"].mean()),
            "mean_conditional_ce": float(metrics["conditional_ce"].mean()),
            "mean_quality": float(metrics["quality"].mean()),
            "mean_net_utility": float(metrics["utility"].mean()),
            "mean_macs": float(metrics["macs"].mean()),
            "route_mass": dict(zip(("STOP", "T", "TI", "I", "IT"), metrics["route_mass"].mean(0).tolist()))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("train", "qualify", "prepare-mnist", "evaluate", "aggregate"), required=True)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--legacy-source", type=Path, required=True)
    parser.add_argument("--method", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, default=Path(__file__).with_name("PROTOCOL.json"))
    parser.add_argument("--seed", type=int, choices=(1103, 2207, 3301), default=1103)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--publication-record", type=Path)
    parser.add_argument("--candidate-file", type=Path)
    parser.add_argument("--mnist-dir", type=Path)
    parser.add_argument("--dataset", choices=("mnist_test", "historical_validation", "historical_test", "historical_confirmation"), default="mnist_test")
    parser.add_argument("--row-start", type=int, default=0)
    parser.add_argument("--row-stop", type=int)
    parser.add_argument("--evaluation-dir", type=Path, action="append", default=[])
    args = parser.parse_args()
    protocol = json.loads(args.protocol.read_text())
    args.output.mkdir(parents=True, exist_ok=False)
    if args.phase == "aggregate":
        result = aggregate(args, protocol, args.output)
    else:
        model = adapter.FrozenDigits(args.input_root, args.legacy_source, args.seed, protocol)
        if args.phase == "train":
            result = train(args, protocol, model, args.output)
        elif args.phase == "qualify":
            method = adapter.module_from_path(args.method, "root_moment_method", protocol["fitting"]["method_sha256"])
            data = model.training_data()
            tree = model.forward_tree(data["x"])
            rewards = model.offline_rewards(tree, data["target"], data["label"])
            result = {"static": model.qualify(data), "incumbent": model.qualify(data, model.incumbent),
                      "arithmetic": frozen_head_arithmetic(method, model, tree, rewards),
                      "source_bindings": bindings(args), "environment": environment(),
                      "evaluation_arrays_parsed": False}
            adapter.write_json(args.output / "QUALIFICATION.json", result)
            if result["arithmetic"]["decision_mismatches"]:
                raise AssertionError("Frozen-head arithmetic mismatch")
            finish_manifest(args.output, result)
        elif args.phase == "prepare-mnist":
            verify_publication(args, protocol)
            receipts = adapter.fetch_mnist_files(args.mnist_dir, protocol)
            data, identity = adapter.mnist_test_from_verified_files(args.mnist_dir, protocol)
            result = {"downloads": receipts, "identity": identity, "duplicates": duplicate_audit(model, data),
                      "publication_record_sha256": adapter.sha256(args.publication_record),
                      "source_bindings": bindings(args), "environment": environment()}
            adapter.write_json(args.output / "DATA_IDENTITY.json", result)
            finish_manifest(args.output, result)
        else:
            if args.candidate_file is None:
                parser.error("evaluate requires --candidate-file")
            result = evaluate(args, protocol, model, args.output)
    print(json.dumps({"phase": args.phase, "output": str(args.output), "completed": True,
                      "source_bindings": bindings(args)}), flush=True)
    return result


if __name__ == "__main__":
    main()
