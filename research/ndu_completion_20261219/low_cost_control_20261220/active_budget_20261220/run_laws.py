"""Prepare reused development splits, then export target-blind budget laws."""
import numpy as np

from budget_control import BUDGETS, SEEDS, DYNAMIC, POLICIES, PAYLOAD, NODES, feasible, decisions, law
from common import (arguments, assets, manifest, models, read_npz, sha,
                    verify_freeze, verify_manifest, verify_qualification, write_npz)


def prepare(args, freeze):
    source = assets(args)
    train = read_npz(source["bundle/data/train.npz"])
    validation = read_npz(source["bundle/data/validation_inputs.npz"])
    targets = read_npz(source["bundle/data/validation_targets.npz"])
    for family in ("raw", "pre"):
        retained = read_npz(source[family + "/train_ids.npz"])
        if set(retained) != {"id"} or not np.array_equal(retained["id"], train["id"]):
            raise ValueError("The retained actors used different training input identities")
    if (set(train) != {"x", "target", "label", "id"} or set(validation) != {"x", "id"}
            or set(targets) != {"target", "label", "id"}
            or not np.array_equal(validation["id"], targets["id"])
            or np.intersect1d(train["id"], validation["id"]).size):
        raise ValueError("Original development split identity")
    args.output.mkdir(parents=True, exist_ok=False)
    for split, observed, target, count in (("train", train, train, 1078),
                                          ("validation", validation, targets, 359)):
        if (observed["x"].shape != (count, 128) or observed["id"].shape != (count,)
                or observed["id"].dtype != np.int64 or np.unique(observed["id"]).size != count
                or target["target"].shape != (count, 64) or target["label"].shape != (count,)
                or not np.isin(target["label"], np.arange(10)).all()):
            raise ValueError("Declared split shape")
        for value in (observed["x"], target["target"]):
            if not np.isfinite(value).all() or ((value < 0) | (value > 1)).any():
                raise ValueError("Observed/target range")
        if not np.isin(observed["x"][:, 64:], (0, 1)).all():
            raise ValueError("Observed mask")
        write_npz(args.output / f"{split}_inputs.npz", x=observed["x"], id=observed["id"])
        write_npz(args.output / f"{split}_targets.npz", target=target["target"], label=target["label"], id=target["id"])
    manifest(args.output, "prepare", freeze, reused_development_data=True, new_samples=0)


def export(args, freeze):
    verify_manifest(args.prepared, "prepare", freeze,
                    only=("train_inputs.npz", "validation_inputs.npz"))
    verify_qualification(args.qualification, freeze, args.prepared)
    args.output.mkdir(parents=True, exist_ok=False)
    chunks = []
    for split in ("train", "validation"):
        data = read_npz(args.prepared / f"{split}_inputs.npz")
        for seed in SEEDS:
            generator, parameters = models(args, seed)
            for start in range(0, len(data["id"]), 64):
                inputs, ids = data["x"][start:start + 64], data["id"][start:start + 64]
                # Offline potential states only: the old full-budget tree is never
                # called an executed tight-budget path or charged as its compute.
                tree = generator.tree(inputs)
                saved = {key: tree[key] for key in PAYLOAD}
                saved["id"] = ids
                for budget in BUDGETS:
                    for policy in DYNAMIC:
                        if feasible(policy, budget):
                            chosen = decisions(generator, tree, parameters.get(policy), policy, budget)
                            law(tree, policy, budget, chosen)
                            for node, action in zip(NODES, chosen):
                                saved[f"a::{budget}::{policy}::{node}"] = action
                name = f"{split}_{seed}_{start:04d}.npz"
                write_npz(args.output / name, **saved)
                chunks.append(dict(file=name, split=split, seed=seed, start=start, count=len(ids)))
    manifest(args.output, "law_export", freeze, chunks=chunks,
             prepared_manifest_sha256=sha(args.prepared / "manifest.json"),
             qualification_sha256=sha(args.qualification),
             feasibility={str(b): {p: feasible(p, b) for p in POLICIES} for b in BUDGETS},
             targets_read=False, generator_catalog_budget=18000, catalog_is_single_path=False)


if __name__ == "__main__":
    args = arguments(__doc__, ("prepare", "export"))
    freeze = verify_freeze(args, include_targets=args.command == "prepare")
    (prepare if args.command == "prepare" else export)(args, freeze)
    if verify_freeze(args, include_targets=args.command == "prepare") != freeze:
        raise ValueError("Source identity changed")
