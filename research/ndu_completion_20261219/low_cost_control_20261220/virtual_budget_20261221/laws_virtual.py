"""Export virtual-coordinate exact laws, then score and reuse fixed static comparisons."""
import shutil
import numpy as np

from virtual_control import (BUDGETS, DYNAMIC, FEES, NODES, PAYLOAD, POLICIES, ROUTES, SEEDS,
                             SLICES, STATIC, complete_menu_budget, decisions, feasible, law)
from common_virtual import (STAGE_HASHES, arguments, baseline, manifest, models, read_npz,
                            sha, verify_freeze, verify_manifest, verify_qualification, write_json, write_npz)
from score_laws import cell_key, leaf_metrics

METRICS = ("G", "macs", "accuracy", "weighted_mse", "routes")


def export(args, freeze):
    verify_qualification(args, freeze)
    original = baseline(args, "law_export")
    args.output.mkdir(parents=True, exist_ok=False)
    laws, full_menu_equalities = 0, 0
    for split in ("train", "validation"):
        data = read_npz(args.baseline / "prepared" / f"{split}_inputs.npz")
        for seed in SEEDS:
            generator, parameters = models(args, seed)
            at = 0
            for chunk in original["chunks"]:
                if chunk["split"] != split or chunk["seed"] != seed:
                    continue
                end = at + chunk["count"]
                prior = read_npz(args.baseline / "law_export" / chunk["file"])
                if chunk["start"] != at or not np.array_equal(prior["id"], data["id"][at:end]):
                    raise ValueError("Fixed old catalog/input order")
                tree = generator.tree(data["x"][at:end])
                if any(not np.array_equal(tree[name], prior[name]) for name in PAYLOAD):
                    raise AssertionError("The frozen generator catalog changed")
                saved = {name: prior[name] for name in (*PAYLOAD, "id")}
                for budget in BUDGETS:
                    for policy in DYNAMIC:
                        if not feasible(policy, budget):
                            continue
                        chosen = decisions(generator, tree, parameters.get(policy), policy, budget)
                        mass, macs = law(tree, policy, budget, chosen)
                        old_actions = [prior[f"a::{budget}::{policy}::{node}"] for node in NODES]
                        old_mass, old_macs = law(prior, policy, budget, old_actions)
                        if not np.array_equal(macs, old_macs):
                            raise AssertionError("Virtual coordinates changed physical route costs")
                        saved[cell_key(budget, policy, "law_total_variation")] = 0.5 * np.abs(mass - old_mass).sum(1)
                        for node, action in zip(NODES, chosen):
                            saved[f"a::{budget}::{policy}::{node}"] = action
                        if budget >= complete_menu_budget(policy):
                            ref = [prior[f"a::18000::{policy}::{node}"] for node in NODES]
                            reference, reference_macs = law(prior, policy, 18000, ref)
                            if (not np.array_equal(mass, reference) or not np.array_equal(macs, reference_macs)
                                    or not all(np.array_equal(a, b) for a, b in zip(chosen, ref))):
                                raise AssertionError("Complete-menu law/decisions differ from retained 18k")
                            full_menu_equalities += len(mass)
                        laws += len(mass)
                write_npz(args.output / chunk["file"], **saved)
                at = end
            if at != len(data["id"]):
                raise ValueError("Incomplete catalog coverage")
    if laws != 357813:
        raise AssertionError("Unexpected complete dynamic policy-input law count")
    manifest(args.output, "law_export", freeze, chunks=original["chunks"], dynamic_policy_input_laws=laws,
        terminal_mass_entries=laws * 320, full_menu_input_law_equalities=full_menu_equalities,
        generator_catalog_budget=18000, catalog_is_actual_single_path=False,
        original_catalog_manifest_sha256=STAGE_HASHES["law_export"],
        qualification_report_sha256=sha(args.qualification), raw_targets_read=False, raw_targets_hashed=False)


def score(args, freeze):
    exported = verify_manifest(args.export, "law_export", freeze)
    args.output.mkdir(parents=True, exist_ok=False)
    rows = []
    for split in ("train", "validation"):
        targets = read_npz(args.baseline / "prepared" / f"{split}_targets.npz")
        for seed in SEEDS:
            old = read_npz(args.baseline / "law_scores" / f"{split}_{seed}.npz")
            if not np.array_equal(targets["id"], old["id"]):
                raise ValueError("Old score and reused target identity/order")
            gathered, at = {}, 0
            for chunk in exported["chunks"]:
                if chunk["split"] != split or chunk["seed"] != seed:
                    continue
                tree = read_npz(args.export / chunk["file"])
                end = at + chunk["count"]
                if chunk["start"] != at or not np.array_equal(tree["id"], targets["id"][at:end]):
                    raise ValueError("New exact-law chunk order")
                joint, correct, mse = leaf_metrics(tree, targets["target"][at:end], targets["label"][at:end])
                for budget in BUDGETS:
                    for policy in DYNAMIC:
                        if not feasible(policy, budget):
                            continue
                        chosen = [tree[f"a::{budget}::{policy}::{node}"] for node in NODES]
                        mass, costs = law(tree, policy, budget, chosen)
                        values = dict(G=(mass * joint).sum(1), macs=(mass * costs).sum(1),
                                      accuracy=(mass * correct).sum(1), weighted_mse=(mass * mse).sum(1),
                                      routes=np.stack([mass[:, part].sum(1) for part in SLICES], 1),
                                      law_total_variation=tree[cell_key(budget, policy, "law_total_variation")])
                        if any(not np.isfinite(value).all() for value in values.values()) or np.any(values["macs"] > budget + 1e-8):
                            raise AssertionError("Nonfinite metric or expected cost beyond the physical bound")
                        for field, value in values.items():
                            gathered.setdefault(cell_key(budget, policy, field), []).append(value)
                at = end
            if at != len(targets["id"]):
                raise ValueError("Incomplete score coverage")
            saved = {key: np.concatenate(parts) for key, parts in gathered.items()}
            for budget in BUDGETS:
                for policy in STATIC:
                    if feasible(policy, budget):
                        for field in METRICS:
                            key = cell_key(budget, policy, field)
                            saved[key] = old[key].copy()
            write_npz(args.output / f"{split}_{seed}.npz", id=targets["id"], **saved)
            for budget in BUDGETS:
                for policy in POLICIES:
                    row = dict(split=split, seed=seed, budget=budget, policy=policy, n=at,
                        status="complete" if feasible(policy, budget) else "no_complete_path",
                        G=None, macs=None, accuracy=None, weighted_mse=None, routes=None,
                        original_static_reused=policy in STATIC)
                    if feasible(policy, budget):
                        row.update({field: float(saved[cell_key(budget, policy, field)].mean()) for field in METRICS[:-1]})
                        row["routes"] = {route or "STOP": float(value) for route, value in
                                         zip(ROUTES, saved[cell_key(budget, policy, "routes")].mean(0))}
                        row["utility_by_fee"] = {str(fee): row["G"] - fee * row["macs"] for fee in FEES}
                    rows.append(row)
    shutil.copyfile(args.baseline / "law_scores/selection.json", args.output / "selection.json")
    write_json(args.output / "summary.json", dict(rows=rows, exact_law=True, dynamic_policies_rescored=True,
        static_metrics_and_selection_reused=True, selection_changed=False, training_updates=0, new_samples=0))
    manifest(args.output, "law_scores", freeze, law_export_manifest_sha256=sha(args.export / "manifest.json"),
        original_score_manifest_sha256=STAGE_HASHES["law_scores"], static_selection_reused=True,
        original_static_selection_sha256=sha(args.baseline / "law_scores/selection.json"), raw_targets_read=True)


if __name__ == "__main__":
    args = arguments(__doc__, ("export", "score"))
    freeze = verify_freeze(args, include_targets=args.command == "score")
    (export if args.command == "export" else score)(args, freeze)
    if verify_freeze(args, include_targets=args.command == "score") != freeze:
        raise ValueError("Frozen identities changed during the role-scoped source call")
