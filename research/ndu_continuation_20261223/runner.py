"""Fit, select, seal, then score the frozen-generator continuation experiment."""
import argparse
import hashlib
import json
import platform
import time
from pathlib import Path

import numpy as np

from fit_policy import (FEE, ROUTES, child_targets, fit_candidates, metrics,
                        response_diagnostics, root_targets, route_laws, predict)
from numpy_model import build_tree, load_weights, quality, rollout

SEEDS = (1103, 2207, 3301)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def serial(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(type(value).__name__)


def write(path, value):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False, default=serial)
        handle.write(chr(10))


def arrays(path):
    with np.load(path, allow_pickle=False) as source:
        return {k: source[k].copy() for k in source.files}


def subset(tree, indices):
    return {k: v[indices] for k, v in tree.items()}


def width_tree(tree, width):
    return {k: v[..., :width] if k.startswith("features_") else v for k, v in tree.items()}


def train_and_select(bundle, out):
    protocol = json.loads(Path(__file__).with_name("PROTOCOL.json").read_text())
    family = protocol.get("head_family", "additive")
    if family not in ("additive", "token-conditioned"):
        raise ValueError("Unregistered head family")
    train = arrays(bundle / "data/train.npz")
    validation = arrays(bundle / "data/validation_inputs.npz")
    truth = arrays(bundle / "data/validation_targets.npz")
    if not np.array_equal(validation["id"], truth["id"]):
        raise ValueError("Validation identity mismatch")
    if len(train["id"]) != 1078 or len(np.unique(train["id"])) != 1078:
        raise ValueError("Unexpected training population")
    order = np.random.default_rng(20261223).permutation(np.argsort(train["id"]))
    child_ids, root_ids = order[:539], order[539:]
    write(out / "training_split.json", dict(child_ids=train["id"][child_ids],
          root_ids=train["id"][root_ids], train_sha256=digest(bundle / "data/train.npz"),
          test_read=False))
    write(out / "selection_inputs.json", {name: digest(bundle / "data" / name)
          for name in ("train.npz", "validation_inputs.npz", "validation_targets.npz")})
    choices = {}
    for seed in SEEDS:
        start = time.perf_counter()
        checkpoint = bundle / f"run/training/seed_{seed}/joint.npz"
        weights = load_weights(checkpoint)
        tree = build_tree(weights, train["x"], width=100)
        rewards = quality(tree, train["target"], train["label"])
        child_tree, root_tree = subset(tree, child_ids), subset(tree, root_ids)
        child_rewards, root_rewards = subset(rewards, child_ids), subset(rewards, root_ids)
        vt = build_tree(weights, validation["x"], width=100)
        vq = quality(vt, truth["target"], truth["label"])
        static = {r: metrics(vt, vq, truth["target"], truth["label"], static_route=r)[1]
                  for r in ROUTES}
        static_route = max(ROUTES, key=lambda r: static[r]["utility"])
        selected, grids = {}, {}
        for width in (100, 90):
            candidates = fit_candidates(width_tree(child_tree, width), child_rewards,
                                        width_tree(root_tree, width), root_rewards, width,
                                        token_conditioned=family == "token-conditioned")
            grid = []
            for candidate in candidates:
                summary = metrics(width_tree(vt, width), vq, truth["target"],
                                  truth["label"], policy=candidate)[1]
                grid.append(dict(ridge=candidate["ridge"], margin=candidate["margin"], **summary))
            best = max(range(len(grid)), key=lambda i: grid[i]["utility"])
            selected[str(width)] = candidates[best]
            grids[str(width)] = dict(candidates=grid, selected_index=best)
            selected_tree, policy = width_tree(vt, width), candidates[best]
            response_t, response_i = child_targets(selected_tree, vq)
            responses = dict(after_t=response_t, after_i=response_i,
                             root=root_targets(policy, selected_tree, vq))
            probabilities = dict(after_t=vt["p0"][..., None] * vt["p_t"],
                                 after_i=vt["p0"], root=vt["p0"])
            grids[str(width)]["validation_response_diagnostics"] = {
                name: response_diagnostics(predict(policy[name], selected_tree[
                    "features_root" if name == "root" else "features_" + name]),
                    responses[name], probabilities[name])
                for name in ("root", "after_t", "after_i")}
        primary = grids["100"]["candidates"][grids["100"]["selected_index"]]
        choices[str(seed)] = dict(head_family=family,
            coefficient_scalar_count={str(width): sum(np.asarray(head[key]).size
                for head in (selected[str(width)][name] for name in ("root", "after_t", "after_i"))
                for key in ("weight", "bias")) for width in (100, 90)},
            policies=selected, validation=grids, static=static,
            static_route=static_route, fallback_dynamic=primary["utility"] > static[static_route]["utility"],
            checkpoint_sha256=digest(checkpoint), wall_seconds=time.perf_counter() - start)
        write(out / f"selection_{seed}.json", choices[str(seed)])
        print(json.dumps(dict(stage="fit_and_validation", seed=seed,
                             seconds=choices[str(seed)]["wall_seconds"],
                             validation_dynamic=primary["utility"],
                             validation_static=static[static_route]["utility"])), flush=True)
        del tree, rewards, child_tree, root_tree, vt, vq
    write(out / "policies.json", choices)
    write(out / "SELECTION_FIXED_BEFORE_TEST.json",
          dict(policies_sha256=digest(out / "policies.json"),
               training_split_sha256=digest(out / "training_split.json"),
               test_data_read=False, selection_complete=True))
    return choices


def decomposition(tree, rewards, target, label, policy, static_route):
    dynamic = metrics(tree, rewards, target, label, policy=policy)[1]
    static = {r: metrics(tree, rewards, target, label, static_route=r)[1] for r in ROUTES}
    frequencies = {r: float(mass.sum(tuple(range(1, mass.ndim))).mean())
                   for r, (mass, cost) in route_laws(tree, policy=policy).items()}
    mixture_quality = sum(frequencies[r] * static[r]["quality"] for r in ROUTES)
    mixture_utility = sum(frequencies[r] * static[r]["utility"] for r in ROUTES)
    generated_macs = sum(frequencies[r] * static[r]["macs"] for r in ROUTES)
    selection = dynamic["quality"] - mixture_quality
    mixture_loss = static[static_route]["utility"] - mixture_utility
    control_fee = FEE * (dynamic["macs"] - generated_macs)
    gap = dynamic["utility"] - static[static_route]["utility"]
    residual = gap - (selection - mixture_loss - control_fee)
    if abs(residual) > 1e-10:
        raise ArithmeticError("Selection/cost decomposition mismatch")
    return dict(selection=selection, mixture_loss=mixture_loss, control_fee=control_fee,
                gap=gap, residual=residual,
                reference="validation-selected static; mixture_loss can be negative")


def score_after_seal(bundle, out):
    seal = json.loads((out / "SELECTION_FIXED_BEFORE_TEST.json").read_text())
    if digest(out / "policies.json") != seal["policies_sha256"]:
        raise ValueError("Selected policy identity changed")
    choices = json.loads((out / "policies.json").read_text())
    if digest(out / "training_split.json") != seal["training_split_sha256"]:
        raise ValueError("Training split identity changed")
    inputs = arrays(bundle / "data/test_inputs.npz")
    targets = arrays(bundle / "data/test_targets.npz")
    write(out / "scoring_inputs.json", {name: digest(bundle / "data" / name)
          for name in ("test_inputs.npz", "test_targets.npz")})
    if not np.array_equal(inputs["id"], targets["id"]) or len(inputs["id"]) != 360:
        raise ValueError("Test identities or population changed")
    summaries, deltas, evidence = {}, [], {"id": inputs["id"]}
    for seed in SEEDS:
        selected = choices[str(seed)]
        checkpoint = bundle / f"run/training/seed_{seed}/joint.npz"
        if digest(checkpoint) != selected["checkpoint_sha256"]:
            raise ValueError("Generator changed")
        weights = load_weights(checkpoint)
        tree = build_tree(weights, inputs["x"], width=100)
        rewards = quality(tree, targets["target"], targets["label"])
        baseline_rows, baseline = metrics(tree, rewards, targets["target"], targets["label"],
                                           static_route=selected["static_route"])
        summary = dict(static=baseline, static_route=selected["static_route"], dynamic={})
        for width in (100, 90):
            tw, policy = width_tree(tree, width), selected["policies"][str(width)]
            rows, means = metrics(tw, rewards, targets["target"], targets["label"], policy=policy)
            summary["dynamic"][str(width)] = means
            summary["dynamic"][str(width)]["decomposition"] = decomposition(
                tw, rewards, targets["target"], targets["label"], policy, selected["static_route"])
            for name, values in rows.items():
                evidence[f"seed{seed}_width{width}_{name}"] = values
            if width == 100:
                deltas.append(rows["utility"] - baseline_rows["utility"])
        summary["fallback_dynamic"] = selected["fallback_dynamic"]
        summary["fallback"] = (summary["dynamic"]["100"] if selected["fallback_dynamic"] else baseline)
        for name, values in baseline_rows.items():
            evidence[f"seed{seed}_static_{name}"] = values
        actual = {"dynamic": [], "static": []}
        for i, sample_id in enumerate(inputs["id"]):
            order = ("dynamic", "static") if i % 2 == 0 else ("static", "dynamic")
            for mode in order:
                rng = np.random.default_rng(np.random.SeedSequence([20261223, seed, int(sample_id),
                                                                   0 if mode == "dynamic" else 1]))
                began = time.perf_counter()
                record = rollout(weights, inputs["x"][i], selected["policies"]["100"], rng,
                                 static_route=None if mode == "dynamic" else selected["static_route"])
                record["wall_seconds"] = time.perf_counter() - began
                record["id"] = int(sample_id)
                actual[mode].append(record)
        for mode, records in actual.items():
            images = np.array([r["image"] for r in records])
            tokens = np.array([r["token"] for r in records])
            costs = np.array([r["macs"] for r in records])
            if (costs > 18000).any():
                raise ArithmeticError("Actual rollout budget exceeded")
            pixel_weights = 1 + 3 * targets["target"]
            mse = (((images - targets["target"]) ** 2) * pixel_weights).sum(-1) / pixel_weights.sum(-1)
            joint = (tokens == targets["label"]) * (1 - mse)
            evidence[f"seed{seed}_{mode}_sample_image"] = images
            evidence[f"seed{seed}_{mode}_sample_token"] = tokens
            evidence[f"seed{seed}_{mode}_sample_macs"] = costs
            summary[f"sampled_{mode}"] = dict(utility=float((joint - FEE * costs).mean()),
                accuracy=float((tokens == targets["label"]).mean()), pixel_error=float(mse.mean()),
                total_rollout_wall_seconds=sum(r["wall_seconds"] for r in records),
                routes={r or "STOP": sum(x["route"] == r for x in records) for r in ROUTES})
        write(out / f"rollouts_{seed}.json", actual)
        write(out / f"result_{seed}.json", summary)
        summaries[str(seed)] = summary
    stacked = np.stack(deltas)
    paired = stacked.mean(0)
    rng = np.random.default_rng(2026122301)
    bootstrap = paired[rng.integers(360, size=(5000, 360))].mean(1)
    result = dict(schema="hepta.ndu.observable-continuation.results.v1", seeds=summaries,
                  head_family=choices[str(SEEDS[0])].get("head_family", "additive"),
                  primary_mean_gap=float(paired.mean()),
                  primary_per_seed_gap=stacked.mean(1).tolist(),
                  paired_image_bootstrap_95=np.quantile(bootstrap, [0.025, 0.975]).tolist(),
                  image_count=360, generator_seed_count=3,
                  new_independent_corpus=False, generator_updated=False,
                  selection_sha256=seal["policies_sha256"])
    with (out / "per_input.npz").open("xb") as handle:
        np.savez_compressed(handle, **evidence)
    write(out / "results.json", result)
    return result


def run(bundle, output):
    bundle, out = Path(bundle), Path(output)
    out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    source = Path(__file__).resolve().parent
    sources = {n: digest(source / n) for n in ("runner.py", "fit_policy.py", "numpy_model.py", "PROTOCOL.json")}
    write(out / "environment.json", dict(python=platform.python_version(), numpy=np.__version__,
          source_sha256=sources, mode="frozen generator NumPy replay; fitted heads float64"))
    train_and_select(bundle, out)
    result = score_after_seal(bundle, out)
    if any(digest(source / n) != value for n, value in sources.items()):
        raise RuntimeError("Source changed during execution")
    write(out / "completion.json", dict(status="completed", wall_seconds=time.perf_counter() - started,
                                       primary_mean_gap=result["primary_mean_gap"]))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.bundle, args.output), default=serial, allow_nan=False))
