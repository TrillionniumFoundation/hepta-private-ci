"""New dynamic single paths with unchanged RNG; original static outputs are reused."""
import gzip
import json
import numpy as np

from virtual_control import (BUDGETS, NODES, PATH_POLICIES, PRIMARY_FEE, ROUTES, SEEDS,
                             complete_menu_budget, feasible, law)
from common_virtual import (STAGE_HASHES, arguments, baseline, manifest, models, read_json,
                            read_npz, sha, verify_freeze, verify_manifest, verify_qualification, write_json, write_npz)
from virtual_checks import checked_rollout, common_scientific_fields, leaf_index, random_seed, serializable
from frozen_generator import terminal_layout


def export(args, freeze):
    verify_qualification(args, freeze)
    catalog = verify_manifest(args.export, "law_export", freeze)
    old_manifest = baseline(args, "path_export")
    reference = {}
    with gzip.open(args.baseline / "path_export/traces.jsonl.gz", "rt") as handle:
        for line in handle:
            record = json.loads(line)
            if record["output"]["budget"] == 18000 and record["requested_policy"] in PATH_POLICIES:
                key = (record["seed"], record["policy"], record["input_id"])
                if key in reference:
                    raise ValueError("Duplicate old full-budget trace")
                reference[key] = record["output"]
    if len(reference) != 3231:
        raise ValueError("Incomplete fixed old 18k dynamic reference")
    data = read_npz(args.baseline / "prepared/validation_inputs.npz")
    args.output.mkdir(parents=True, exist_ok=False)
    configs, records, full_menu_equalities, largest_error = [], 0, 0, 0.0
    layer_calls = actor_calls = 0
    with (args.output / "traces.jsonl.gz").open("xb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as trace:
            for seed in SEEDS:
                generator, parameters = models(args, seed)
                parts = [read_npz(args.export / chunk["file"]) for chunk in catalog["chunks"]
                         if chunk["split"] == "validation" and chunk["seed"] == seed]
                if not parts or any(set(part) != set(parts[0]) for part in parts):
                    raise ValueError("Inconsistent virtual catalog membership")
                tree = {key: np.concatenate([part[key] for part in parts]) for key in parts[0]}
                if not np.array_equal(tree["id"], data["id"]):
                    raise ValueError("Virtual catalog order differs from physical inputs")
                layout = terminal_layout(tree)
                for budget in BUDGETS:
                    for policy in PATH_POLICIES:
                        config = dict(seed=seed, budget=budget, requested_policy=policy, policy=policy,
                                      status="no_complete_path", count=0, file=None)
                        configs.append(config)
                        if not feasible(policy, budget):
                            continue
                        chosen = [tree[f"a::{budget}::{policy}::{node}"] for node in NODES]
                        mass, costs = law(tree, policy, budget, chosen)
                        filename = f"{seed}_{budget}_{policy}.npz"
                        previous = read_npz(args.baseline / "path_export" / filename)
                        if not np.array_equal(previous["id"], data["id"]):
                            raise ValueError("Same-budget original path identity")
                        payloads = []
                        for index, input_id in enumerate(data["id"]):
                            sample_seed = random_seed(seed, input_id)
                            out = checked_rollout(generator, data["x"][index:index + 1], parameters.get(policy),
                                                  policy, budget, sample_seed)
                            leaf = leaf_index(out)
                            error = float(np.max(np.abs(layout["image"][index, leaf] - out["image"])))
                            probability = float(np.prod([draw["probability"] for draw in out["samples"]]))
                            if (mass[index, leaf] <= 0 or costs[leaf] != out["macs"] or error > 1e-12
                                    or layout["token"][index, leaf] != out["token"]
                                    or abs(probability - mass[index, leaf]) > 1e-12
                                    or previous["sample_seed"][index] != sample_seed):
                                raise AssertionError("Single path law/payload/cost/shared RNG mismatch")
                            equality = None
                            if budget >= complete_menu_budget(policy):
                                equality = common_scientific_fields(out) == common_scientific_fields(reference[seed, policy, int(input_id)])
                                if not equality:
                                    raise AssertionError("Complete-menu actual scientific fields differ from old 18k")
                                full_menu_equalities += 1
                            old_difference = dict(token_equal=out["token"] == int(previous["token"][index]),
                                image_max_abs_difference=float(np.max(np.abs(out["image"] - previous["image"][index]))),
                                route_equal=out["route"] == str(previous["route"][index]),
                                delta_macs=out["macs"] - int(previous["macs"][index]))
                            record = dict(seed=seed, input_id=int(input_id), policy=policy, sample_seed=sample_seed,
                                leaf_index=leaf, law_probability=float(mass[index, leaf]), max_image_abs_difference=error,
                                complete_menu_18k_common_fields_equal=equality, original_coordinate=old_difference,
                                output=serializable(out))
                            trace.write((json.dumps(record, sort_keys=True, allow_nan=False) + "\n").encode())
                            payloads.append(out)
                            records += 1
                            layer_calls += len(out["linear_calls"])
                            actor_calls += len(out["trace"])
                            largest_error = max(largest_error, error)
                        write_npz(args.output / filename, id=data["id"],
                            token=np.asarray([out["token"] for out in payloads], dtype=np.int64),
                            image=np.stack([out["image"] for out in payloads]), route=np.asarray([out["route"] for out in payloads]),
                            macs=np.asarray([out["macs"] for out in payloads], dtype=np.int64),
                            sample_seed=np.asarray([random_seed(seed, i) for i in data["id"]], dtype=np.uint64))
                        config.update(status="complete", count=len(payloads), file=filename)
    if records != 37695:
        raise AssertionError("Incomplete frozen dynamic path schedule")
    reused = [row for row in old_manifest["configurations"] if row["requested_policy"] == "selected_static"]
    if sum(row["count"] for row in reused) != 14001:
        raise AssertionError("Original static reuse schedule changed")
    write_json(args.output / "static_reuse.json", dict(configurations=reused, new_static_paths=0,
        original_path_export_manifest_sha256=STAGE_HASHES["path_export"], original_static_path_count=14001))
    manifest(args.output, "path_export", freeze, configurations=configs, records=records,
        full_menu_common_field_equalities=full_menu_equalities, actual_linear_calls=layer_calls,
        actual_actor_decisions=actor_calls, max_image_abs_difference=largest_error,
        law_export_manifest_sha256=sha(args.export / "manifest.json"), qualification_report_sha256=sha(args.qualification),
        original_path_export_manifest_sha256=STAGE_HASHES["path_export"], raw_targets_read=False, raw_targets_hashed=False,
        actual_single_path=True, new_static_paths=0, dispatch_non_linear_cost_not_measured=True)


def score(args, freeze):
    exported = verify_manifest(args.paths, "path_export", freeze)
    scored = verify_manifest(args.scores, "law_scores", freeze)
    if exported["law_export_manifest_sha256"] != scored["law_export_manifest_sha256"]:
        raise ValueError("Path/exact-law identity mismatch")
    target = read_npz(args.baseline / "prepared/validation_targets.npz")
    exact_rows = read_json(args.scores / "summary.json")["rows"]
    old_summary = read_json(args.baseline / "path_scores/summary.json")
    args.output.mkdir(parents=True, exist_ok=False)
    rows = []
    for config in exported["configurations"]:
        row = dict(config, G=None, macs=None, utility=None, accuracy=None, weighted_mse=None)
        if config["status"] == "complete":
            data = read_npz(args.paths / config["file"])
            old = read_npz(args.baseline / "path_scores" / config["file"])
            if (not np.array_equal(data["id"], target["id"]) or not np.array_equal(data["id"], old["id"])
                    or len(data["id"]) != config["count"] or data["image"].shape != target["target"].shape
                    or np.any(data["macs"] > config["budget"]) or not np.isfinite(data["image"]).all()):
                raise ValueError("Saved path/old target/score identity or budget")
            weight = 1 + 3 * target["target"]
            mse = (((data["image"] - target["target"]) ** 2) * weight).sum(1) / weight.sum(1)
            correct = data["token"] == target["label"]
            g = correct * (1 - mse)
            utility = g - PRIMARY_FEE * data["macs"]
            dg, dc = g - old["G"], data["macs"] - old["macs"]
            write_npz(args.output / config["file"], id=data["id"], G=g, macs=data["macs"], utility=utility,
                accuracy=correct, weighted_mse=mse, delta_G_vs_original_coordinate=dg,
                delta_macs_vs_original_coordinate=dc, delta_J_vs_original_coordinate=dg - PRIMARY_FEE * dc)
            exact = next(item for item in exact_rows if item["split"] == "validation" and item["seed"] == config["seed"]
                         and item["budget"] == config["budget"] and item["policy"] == config["policy"])
            row.update(G=float(g.mean()), macs=float(data["macs"].mean()), utility=float(utility.mean()),
                accuracy=float(correct.mean()), weighted_mse=float(mse.mean()),
                route_counts={route or "STOP": int(np.count_nonzero(data["route"] == route)) for route in ROUTES},
                sampled_minus_exact_G=float(g.mean() - exact["G"]),
                sampled_minus_exact_macs=float(data["macs"].mean() - exact["macs"]),
                delta_G_vs_original_coordinate=float(dg.mean()), delta_macs_vs_original_coordinate=float(dc.mean()),
                delta_J_vs_original_coordinate=float((dg - PRIMARY_FEE * dc).mean()))
        rows.append(row)
    reused = [row for row in old_summary["rows"] if row["requested_policy"] == "selected_static"]
    write_json(args.output / "summary.json", dict(rows=rows, reused_static_rows=reused, exact_law=False,
        new_actual_dynamic_paths=exported["records"], new_static_paths=0, original_static_paths_reused=14001,
        primary_fee=PRIMARY_FEE, new_samples=0, replaces_full_law=False, uncertainty_interval=None))
    manifest(args.output, "path_scores", freeze, path_export_manifest_sha256=sha(args.paths / "manifest.json"),
        law_scores_manifest_sha256=sha(args.scores / "manifest.json"),
        original_path_scores_manifest_sha256=STAGE_HASHES["path_scores"], raw_targets_read=True)


if __name__ == "__main__":
    args = arguments(__doc__, ("export", "score"))
    freeze = verify_freeze(args, include_targets=args.command == "score")
    (export if args.command == "export" else score)(args, freeze)
    if verify_freeze(args, include_targets=args.command == "score") != freeze:
        raise ValueError("Frozen identities changed during the role-scoped source call")
