"""Fixed Adam run in standardized coordinates, exported as the original raw actor."""
import argparse
import json
from pathlib import Path
import time

import numpy as np

from coordinates import (HERE, base, identity, require, statistics, standardized, to_standard,
    to_raw, equivalent, diagnostics, digest, FrozenGenerator, terminal_rewards, ARMS,
    visible_features, value_and_gradient)


def train(args):
    bundle, prior, out = map(Path, (args.bundle, args.prior_training, args.output))
    frozen, old_manifest = identity(bundle, prior)
    freeze_sha = base.sha(HERE / "SOURCE_FREEZE.json")
    qualification = json.loads(Path(args.qualification).read_text())
    require(qualification["status"] == "passed" and qualification["source_freeze_sha256"] == freeze_sha,
            "Qualification identity mismatch")
    data = base.read_npz(bundle / "data/train.npz")
    require(data["x"].shape == (1078, 128), "Expected the retained training archive")
    out.mkdir(parents=True, exist_ok=False)
    with (out / "train_ids.npz").open("xb") as handle:
        handle.write((prior / "train_ids.npz").read_bytes())
    manifest = dict(schema="hepta.low-cost.preconditioned.training.v1", source_sha256=base.sources(),
        preconditioned_source_sha256=frozen["source_sha256"], source_freeze_sha256=freeze_sha,
        prior_training_manifest_sha256=base.sha(prior / "manifest.json"),
        qualification_sha256=base.sha(args.qualification), train_sha256=frozen["train_sha256"],
        numpy_version=np.__version__, evaluation_inputs_read=False, evaluation_targets_read=False, seeds={})
    for seed in base.SEEDS:
        tree = FrozenGenerator(base.checkpoint(bundle, seed)).tree(data["x"])
        rewards = terminal_rewards(tree, data["target"], data["label"])
        saved_batches = base.read_npz(prior / f"{seed}_batches.npz")
        batches = saved_batches["indices"]
        require(batches.shape == (600, 64) and np.array_equal(saved_batches["train_ids"], data["id"]), "Batch identity mismatch")
        require(np.array_equal(batches, np.random.default_rng(seed + 800000).integers(1078, size=(600, 64))), "Batch sequence changed")
        with (out / f"{seed}_batches.npz").open("xb") as handle:
            handle.write((prior / f"{seed}_batches.npz").read_bytes())
        for arm in ARMS:
            started = time.perf_counter()
            old = base.read_npz(prior / f"{seed}_{arm}.npz")
            initial_raw = [old["initial_weight"], old["initial_bias"]]
            features = visible_features(tree, arm)
            mean, std, scale = statistics(features)
            require(digest([mean, std, scale]) == qualification["runs"][f"{seed}_{arm}"]["statistics_sha256"], "Statistics changed")
            normalized = standardized(features, mean, scale)
            parameters = to_standard(initial_raw, mean, scale)
            initial_standard = [p.copy() for p in parameters]
            initial_check = equivalent(tree, rewards, features, normalized, initial_raw, parameters)
            report, routes = {}, {"id": data["id"]}
            for mode in ("stochastic", "greedy"):
                key = "initial_" + mode
                report[key], routes[key] = diagnostics(tree, rewards, features, initial_raw, greedy=mode == "greedy")
            moments = [[np.zeros_like(p) for p in parameters] for _ in range(2)]
            with (out / f"{seed}_{arm}.jsonl").open("x", encoding="utf-8") as log:
                for step, indices in enumerate(batches, 1):
                    begin = time.perf_counter()
                    local = {k: tree[k][indices] for k in ("p0", "pt", "pit")}
                    reward = {k: v[indices] for k, v in rewards.items()}
                    feature = [x[indices] for x in normalized]
                    before, gradient = value_and_gradient(local, reward, feature, parameters)
                    raw_gradient = [scale[:, None] * gradient[0] + mean[:, None] * gradient[1], gradient[1]]
                    for j, grad in enumerate(gradient):
                        require(np.isfinite(grad).all(), "Nonfinite gradient")
                        moments[0][j] = .9 * moments[0][j] + .1 * grad
                        moments[1][j] = .999 * moments[1][j] + .001 * grad ** 2
                        parameters[j] += .03 * (moments[0][j] / (1 - .9 ** step)) / (np.sqrt(moments[1][j] / (1 - .999 ** step)) + 1e-8)
                        require(np.isfinite(parameters[j]).all(), "Nonfinite parameters")
                    after, _ = diagnostics(local, reward, feature, parameters)
                    record = dict(step=step, utility_before_update=float(before.mean()),
                        after_update=after, gradient_std_norm=float(np.sqrt(sum((g ** 2).sum() for g in gradient))),
                        gradient_raw_norm=float(np.sqrt(sum((g ** 2).sum() for g in raw_gradient))),
                        parameter_std_sha256=digest(parameters), batch_indices_sha256=digest([indices]),
                        seconds=time.perf_counter() - begin)
                    log.write(json.dumps(record, sort_keys=True, allow_nan=False) + "\n")
                    log.flush()
            raw = to_raw(parameters, mean, scale)
            final_check = equivalent(tree, rewards, features, normalized, raw, parameters)
            for mode in ("stochastic", "greedy"):
                key = "final_" + mode
                report[key], routes[key] = diagnostics(tree, rewards, features, raw, greedy=mode == "greedy")
                report["prior_final_" + mode], _ = diagnostics(tree, rewards, features,
                    [old["weight"], old["bias"]], greedy=mode == "greedy")
            base.write_npz(out / f"{seed}_{arm}.npz", weight=raw[0], bias=raw[1],
                initial_weight=initial_raw[0], initial_bias=initial_raw[1], mean=mean, population_std=std, scale=scale,
                standard_weight=parameters[0], standard_bias=parameters[1],
                standard_initial_weight=initial_standard[0], standard_initial_bias=initial_standard[1])
            base.write_npz(out / f"{seed}_{arm}_train_routes.npz", **routes)
            base.write_json(out / f"{seed}_{arm}.json", dict(full_training=report,
                initial_equivalence=initial_check, final_equivalence=final_check,
                floored_columns=int((std < 1e-3).sum()), statistics_sha256=digest([mean, std, scale]),
                actual_steps=600, seconds=time.perf_counter() - started))
            print(json.dumps(dict(seed=seed, arm=arm, completed_steps=600,
                                  final_train=report["final_stochastic"])), flush=True)
        manifest["seeds"][str(seed)] = old_manifest["seeds"][str(seed)]
    require(identity(bundle, prior)[0] == frozen and base.sha(HERE / "SOURCE_FREEZE.json") == freeze_sha, "Source changed during training")
    manifest["files"] = {p.name: base.sha(p) for p in sorted(out.iterdir()) if p.is_file()}
    base.write_json(out / "manifest.json", manifest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "prior-training", "qualification", "output"):
        parser.add_argument("--" + name, required=True)
    train(parser.parse_args())
