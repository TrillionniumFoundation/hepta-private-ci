"""Target-blind actual budget paths, followed by separate descriptive scoring."""
import gzip
import json

import numpy as np

from budget_control import BUDGETS, SEEDS, DYNAMIC, NODES, PRIMARY_FEE, ROUTES, feasible, law
from common import (arguments, manifest, models, read_json, read_npz, sha, verify_freeze,
                    verify_manifest, verify_qualification, write_json, write_npz)
from frozen_generator import terminal_layout
from path_checks import checked_rollout, leaf_index, random_seed, serializable

PATH_POLICIES = ("raw_confidence", "pre_confidence", "original", "selected_static")


def export(args, freeze):
    verify_manifest(args.prepared, "prepare", freeze, only=("validation_inputs.npz",))
    catalog = verify_manifest(args.export, "law_export", freeze)
    verify_manifest(args.scores, "law_scores", freeze, only=("selection.json",))
    selection = read_json(args.scores / "selection.json")
    if (selection["source_freeze_sha256"] != freeze
            or selection["law_export_manifest_sha256"] != sha(args.export / "manifest.json")
            or catalog["prepared_manifest_sha256"] != sha(args.prepared / "manifest.json")):
        raise ValueError("Frozen selection/catalog/input binding")
    verify_qualification(args.qualification, freeze, args.prepared)
    data = read_npz(args.prepared / "validation_inputs.npz")
    args.output.mkdir(parents=True, exist_ok=False)
    configurations, records, largest_error = [], 0, 0.0
    with (args.output / "traces.jsonl.gz").open("xb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as trace:
            for seed in SEEDS:
                generator, parameters = models(args, seed)
                parts = [read_npz(args.export / chunk["file"]) for chunk in catalog["chunks"]
                         if chunk["seed"] == seed and chunk["split"] == "validation"]
                if not parts or any(set(part) != set(parts[0]) for part in parts):
                    raise ValueError("Inconsistent saved catalog chunks")
                tree = {key: np.concatenate([part[key] for part in parts]) for key in parts[0]}
                if not np.array_equal(tree["id"], data["id"]):
                    raise ValueError("Catalog order differs from reused validation inputs")
                layout = terminal_layout(tree)
                for budget in BUDGETS:
                    for name in PATH_POLICIES:
                        choice = selection["choices"][str(budget)][str(seed)][str(PRIMARY_FEE)]
                        policy = (choice["policy"] if choice is not None else None) if name == "selected_static" else name
                        config = dict(seed=seed, budget=budget, requested_policy=name, policy=policy,
                                      status="no_complete_path", count=0, file=None)
                        configurations.append(config)
                        if policy is None or not feasible(policy, budget):
                            continue
                        actions = [tree[f"a::{budget}::{policy}::{node}"] for node in NODES] if policy in DYNAMIC else None
                        mass, costs = law(tree, policy, budget, actions)
                        payloads = []
                        for index, input_id in enumerate(data["id"]):
                            sample_seed = random_seed(seed, input_id)
                            out = checked_rollout(generator, data["x"][index:index + 1], parameters.get(policy),
                                                  policy, budget, sample_seed)
                            leaf = leaf_index(out)
                            error = float(np.max(np.abs(layout["image"][index, leaf] - out["image"])))
                            probability = float(np.prod([draw["probability"] for draw in out["samples"]]))
                            if (mass[index, leaf] <= 0 or costs[leaf] != out["macs"]
                                    or layout["token"][index, leaf] != out["token"] or error > 1e-12
                                    or abs(probability - mass[index, leaf]) > 1e-12):
                                raise AssertionError("Actual path differs from its frozen exact law")
                            largest_error = max(largest_error, error)
                            record = dict(seed=seed, input_id=int(input_id), requested_policy=name, policy=policy,
                                          sample_seed=sample_seed, leaf_index=leaf, law_probability=float(mass[index, leaf]),
                                          max_image_abs_difference=error, output=serializable(out))
                            trace.write((json.dumps(record, sort_keys=True, allow_nan=False) + "\n").encode())
                            payloads.append(out)
                            records += 1
                        filename = f"{seed}_{budget}_{name}.npz"
                        write_npz(args.output / filename, id=data["id"],
                                  token=np.asarray([out["token"] for out in payloads], dtype=np.int64),
                                  image=np.stack([out["image"] for out in payloads]),
                                  route=np.asarray([out["route"] for out in payloads]),
                                  macs=np.asarray([out["macs"] for out in payloads], dtype=np.int64),
                                  sample_seed=np.asarray([random_seed(seed, i) for i in data["id"]], dtype=np.uint64))
                        config.update(status="complete", count=len(payloads), file=filename)
    if records != 51696:
        raise AssertionError("The frozen 3-seed, 14-budget path schedule is incomplete")
    manifest(args.output, "path_export", freeze, configurations=configurations, records=records,
             max_image_abs_difference=largest_error, targets_read=False, targets_hashed=False,
             selection_sha256=sha(args.scores / "selection.json"),
             qualification_sha256=sha(args.qualification),
             law_export_manifest_sha256=sha(args.export / "manifest.json"),
             prepared_manifest_sha256=sha(args.prepared / "manifest.json"),
             rng_recipe="SeedSequence([20261220, seed, input_id]).generate_state(1, uint64)[0]",
             actual_single_path=True, exact_law=False)


def score(args, freeze):
    verify_manifest(args.prepared, "prepare", freeze)
    exported = verify_manifest(args.paths, "path_export", freeze)
    verify_manifest(args.scores, "law_scores", freeze)
    if (exported["prepared_manifest_sha256"] != sha(args.prepared / "manifest.json")
            or exported["selection_sha256"] != sha(args.scores / "selection.json")):
        raise ValueError("Path/target/static-selection binding")
    target = read_npz(args.prepared / "validation_targets.npz")
    expected = read_json(args.scores / "summary.json")["rows"]
    args.output.mkdir(parents=True, exist_ok=False)
    rows = []
    for config in exported["configurations"]:
        row = dict(config, G=None, macs=None, utility=None, accuracy=None, weighted_mse=None)
        if config["status"] == "complete":
            data = read_npz(args.paths / config["file"])
            if (not np.array_equal(data["id"], target["id"]) or len(data["id"]) != config["count"]
                    or data["image"].shape != target["target"].shape
                    or np.any(data["macs"] > config["budget"]) or not np.isfinite(data["image"]).all()):
                raise ValueError("Saved path payload identity/range")
            weight = 1 + 3 * target["target"]
            mse = (((data["image"] - target["target"]) ** 2) * weight).sum(1) / weight.sum(1)
            correct = data["token"] == target["label"]
            g = correct * (1 - mse)
            utility = g - PRIMARY_FEE * data["macs"]
            write_npz(args.output / config["file"], id=data["id"], G=g, macs=data["macs"], utility=utility,
                      accuracy=correct, weighted_mse=mse)
            exact = next(item for item in expected if item["split"] == "validation" and item["seed"] == config["seed"]
                         and item["budget"] == config["budget"] and item["policy"] == config["policy"])
            row.update(G=float(g.mean()), macs=float(data["macs"].mean()), utility=float(utility.mean()),
                       accuracy=float(correct.mean()), weighted_mse=float(mse.mean()),
                       route_counts={route or "STOP": int(np.count_nonzero(data["route"] == route)) for route in ROUTES},
                       sampled_minus_exact_G=float(g.mean() - exact["G"]),
                       sampled_minus_exact_macs=float(data["macs"].mean() - exact["macs"]))
        rows.append(row)
    write_json(args.output / "summary.json", dict(rows=rows, exact_law=False, primary_fee=PRIMARY_FEE,
        records=exported["records"], reused_validation=True, new_samples=0,
        replaces_full_law=False, uncertainty_interval=None))
    manifest(args.output, "path_scores", freeze, path_export_manifest_sha256=sha(args.paths / "manifest.json"),
             law_scores_manifest_sha256=sha(args.scores / "manifest.json"), targets_read=True)


if __name__ == "__main__":
    args = arguments(__doc__, ("export", "score"))
    freeze = verify_freeze(args, include_targets=args.command == "score")
    (export if args.command == "export" else score)(args, freeze)
    if verify_freeze(args, include_targets=args.command == "score") != freeze:
        raise ValueError("Source identity changed")
