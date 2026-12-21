"""Score all frozen budget laws, then choose feasible statics on reused validation."""
import numpy as np

from budget_control import (BUDGETS, SEEDS, POLICIES, DYNAMIC, STATIC, NODES, FEES,
                            PRIMARY_FEE, ROUTES, SLICES, feasible, law)
from common import (arguments, read_npz, verify_freeze, verify_manifest, write_json,
                    write_npz, manifest, sha)
from frozen_generator import terminal_layout, terminal_rewards


def cell_key(budget, policy, field):
    return f"{budget}::{policy}::{field}"


def leaf_metrics(tree, target, labels):
    rewards = terminal_rewards(tree, target, labels)
    n = len(labels)
    joint = np.concatenate([rewards[name].reshape(n, -1)
                            for name in ("g0", "gt", "gti", "gi", "git")], 1)
    layout = terminal_layout(tree)
    weight = 1 + 3 * target[:, None, :]
    mse = (((layout["image"] - target[:, None, :]) ** 2) * weight).sum(-1) / weight.sum(-1)
    correct = layout["token"] == labels[:, None]
    if not np.allclose(joint, correct * (1 - mse), atol=2e-15, rtol=0):
        raise AssertionError("Reward differs from the frozen joint text/image metric")
    return joint, correct.astype(np.float64), mse


def score(args, freeze):
    verify_manifest(args.prepared, "prepare", freeze)
    exported = verify_manifest(args.export, "law_export", freeze)
    if exported["prepared_manifest_sha256"] != sha(args.prepared / "manifest.json"):
        raise ValueError("Prepared split/export binding")
    args.output.mkdir(parents=True, exist_ok=False)
    rows = []
    for split in ("train", "validation"):
        targets = read_npz(args.prepared / f"{split}_targets.npz")
        for seed in SEEDS:
            gathered = {}
            chunks = [item for item in exported["chunks"] if item["split"] == split and item["seed"] == seed]
            at = 0
            for item in chunks:
                tree = read_npz(args.export / item["file"])
                end = at + item["count"]
                if item["start"] != at or not np.array_equal(tree["id"], targets["id"][at:end]):
                    raise ValueError("Law chunk does not cover the declared input order")
                joint, correct, mse = leaf_metrics(tree, targets["target"][at:end], targets["label"][at:end])
                for budget in BUDGETS:
                    for policy in POLICIES:
                        if not feasible(policy, budget):
                            continue
                        actions = [tree[f"a::{budget}::{policy}::{node}"] for node in NODES] if policy in DYNAMIC else None
                        mass, costs = law(tree, policy, budget, actions)
                        values = dict(G=(mass * joint).sum(1), macs=(mass * costs).sum(1),
                                      accuracy=(mass * correct).sum(1), weighted_mse=(mass * mse).sum(1),
                                      routes=np.stack([mass[:, section].sum(1) for section in SLICES], 1))
                        if not np.isfinite(values["macs"]).all() or np.any(values["macs"] > budget + 1e-8):
                            raise AssertionError("Expected work exceeds a hard per-path budget")
                        for field, value in values.items():
                            gathered.setdefault(cell_key(budget, policy, field), []).append(value)
                at = end
            if at != len(targets["id"]):
                raise ValueError("Missing split rows")
            saved = {key: np.concatenate(parts) for key, parts in gathered.items()}
            write_npz(args.output / f"{split}_{seed}.npz", id=targets["id"], **saved)
            for budget in BUDGETS:
                for policy in POLICIES:
                    row = dict(split=split, seed=seed, budget=budget, policy=policy, n=at,
                               status="complete" if feasible(policy, budget) else "no_complete_path",
                               G=None, macs=None, accuracy=None, weighted_mse=None, routes=None)
                    if feasible(policy, budget):
                        row.update({field: float(saved[cell_key(budget, policy, field)].mean())
                                    for field in ("G", "macs", "accuracy", "weighted_mse")})
                        row["routes"] = {route or "STOP": float(value) for route, value in
                                         zip(ROUTES, saved[cell_key(budget, policy, "routes")].mean(0))}
                        row["utility_by_fee"] = {str(fee): row["G"] - fee * row["macs"] for fee in FEES}
                    rows.append(row)
    choices = {}
    for budget in BUDGETS:
        choices[str(budget)] = {}
        for seed in SEEDS:
            candidates = [row for policy in STATIC for row in rows if row["split"] == "validation"
                          and row["seed"] == seed and row["budget"] == budget
                          and row["policy"] == policy and row["status"] == "complete"]
            choices[str(budget)][str(seed)] = {}
            for fee in FEES:
                best = max(candidates, key=lambda row: row["G"] - fee * row["macs"]) if candidates else None
                choices[str(budget)][str(seed)][str(fee)] = None if best is None else dict(
                    policy=best["policy"], validation_G=best["G"], validation_macs=best["macs"],
                    validation_utility=best["G"] - fee * best["macs"])
    write_json(args.output / "summary.json", dict(rows=rows, price_is_rescoring_only=True,
        reused_development_data=True, new_samples=0, training_updates=0, exact_terminal_leaves=320))
    write_json(args.output / "selection.json", dict(schema="hepta.active-budget.validation-selection.v1",
        source_freeze_sha256=freeze, choices=choices, primary_fee=PRIMARY_FEE,
        tie_order=list(STATIC), selection_split="reused_validation", descriptive_only=True,
        law_export_manifest_sha256=sha(args.export / "manifest.json")))
    manifest(args.output, "law_scores", freeze, law_export_manifest_sha256=sha(args.export / "manifest.json"),
             prepared_manifest_sha256=sha(args.prepared / "manifest.json"), targets_read=True,
             exact_law=True, policy_updates=0)


if __name__ == "__main__":
    args = arguments(__doc__, ())
    freeze = verify_freeze(args, include_targets=True)
    score(args, freeze)
    if verify_freeze(args, include_targets=True) != freeze:
        raise ValueError("Source identity changed")
