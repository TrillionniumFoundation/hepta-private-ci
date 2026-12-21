"""No-update, training-only qualification of fixed coordinate transformations."""
import argparse
from pathlib import Path

import numpy as np

from coordinates import (HERE, base, identity, require, statistics, standardized, to_standard,
    to_raw, standard_gradient, equivalent, digest, FrozenGenerator, terminal_rewards, ARMS,
    visible_features, value_and_gradient)


def qualify(args):
    bundle, prior = Path(args.bundle), Path(args.prior_training)
    frozen, _ = identity(bundle, prior)
    freeze_sha = base.sha(HERE / "SOURCE_FREEZE.json")
    data = base.read_npz(bundle / "data/train.npz")
    require(data["x"].shape == (1078, 128), "Expected retained training inputs")
    result = dict(schema="hepta.low-cost.preconditioner.qualification.v1", status="passed",
        source_freeze_sha256=freeze_sha, train_sha256=frozen["train_sha256"], runs={},
        training_updates=0, validation_read=False, test_read=False, evaluation_targets_read=False)
    for seed in base.SEEDS:
        generator = FrozenGenerator(base.checkpoint(bundle, seed))
        tree = generator.tree(data["x"])
        local = {k: v[:2] for k, v in tree.items()}
        reward = terminal_rewards(local, data["target"][:2], data["label"][:2])
        batch = base.read_npz(prior / f"{seed}_batches.npz")
        require(np.array_equal(batch["train_ids"], data["id"]), "Prior training identifiers differ")
        require(np.array_equal(batch["indices"], np.random.default_rng(seed + 800000).integers(1078, size=(600, 64))), "Prior batches differ")
        for arm in ARMS:
            full = visible_features(tree, arm)
            mean, std, scale = statistics(full)
            normalized = standardized(full, mean, scale)
            count = sum(x.size // 96 for x in full)
            require(count == 1078 * 120 and np.all(scale >= 1e-3), "Statistic measure or floor differs")
            center_error = float(np.max(np.abs(sum(z.reshape(-1, 96).sum(0) for z in normalized) / count)))
            variance_error = float(np.max(np.abs(sum((z.reshape(-1, 96) ** 2).sum(0)
                for z in normalized) / count - (std / scale) ** 2)))
            require(center_error < 1e-8 and variance_error < 1e-8, "Standardized moments mismatch")
            old = base.read_npz(prior / f"{seed}_{arm}.npz")
            raw = [old["initial_weight"], old["initial_bias"]]
            require(np.array_equal(raw[0], np.random.default_rng(seed + 700000).normal(0, .001, (96, 3)))
                    and np.array_equal(raw[1], np.zeros(3)), "Raw initialization changed")
            parameters = to_standard(raw, mean, scale)
            folded = to_raw(parameters, mean, scale)
            roundtrip_error = max(float(np.max(np.abs(a - b))) for a, b in zip(raw, folded))
            require(roundtrip_error < 1e-14, "Initialization roundtrip mismatch")
            feature, z = [x[:2] for x in full], [x[:2] for x in normalized]
            checked = equivalent(local, reward, feature, z, raw, parameters)
            value_raw, gradient_raw = value_and_gradient(local, reward, feature, raw)
            value_std, gradient_std = value_and_gradient(local, reward, z, parameters)
            translated = standard_gradient(gradient_raw, mean, scale)
            chain_error = max(float(np.max(np.abs(a - b))) for a, b in zip(gradient_std, translated))
            require(chain_error < 1e-9 and np.max(np.abs(value_raw - value_std)) < 2e-12, "Gradient coordinate mismatch")
            errors = []
            for group, array in enumerate(parameters):
                for index in np.ndindex(array.shape):
                    old_value = array[index]
                    array[index] = old_value + 1e-6
                    upper = value_and_gradient(local, reward, z, parameters)[0].mean()
                    array[index] = old_value - 1e-6
                    lower = value_and_gradient(local, reward, z, parameters)[0].mean()
                    array[index] = old_value
                    errors.append(abs((upper - lower) / 2e-6 - gradient_std[group][index]))
            require(len(errors) == 291 and max(errors) < 1e-8, "Centered derivative mismatch")
            result["runs"][f"{seed}_{arm}"] = dict(statistics_sha256=digest([mean, std, scale]),
                statistic_rows=count, floored_columns=int((std < 1e-3).sum()),
                normalized_mean_max_abs=center_error, normalized_variance_max_abs_error=variance_error,
                raw_roundtrip_max_abs_error=roundtrip_error, initial_equivalence=checked,
                gradient_chain_max_abs_error=chain_error, finite_difference_coordinates=291,
                finite_difference_max_abs_error=float(max(errors)), batch_archive_sha256=base.sha(prior / f"{seed}_batches.npz"))
    require(identity(bundle, prior)[0] == frozen and base.sha(HERE / "SOURCE_FREEZE.json") == freeze_sha, "Source changed")
    base.write_json(args.output, result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "prior-training", "output"):
        parser.add_argument("--" + name, required=True)
    qualify(parser.parse_args())
