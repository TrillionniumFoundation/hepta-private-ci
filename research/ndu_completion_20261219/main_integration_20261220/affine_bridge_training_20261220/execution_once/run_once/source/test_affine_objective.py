"""Independent artificial-path qualification; no real data or training.

The reference enumerates strings and trigram counts directly. It does not call
the implementation's moments or the frozen bridge's partition/path-statistics
functions to construct expected values or finite-difference objectives.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import itertools
import json
import math
from pathlib import Path
import platform
import sys
import time

import numpy as np


BRIDGE_RELATIVE = Path(
    "research/ndu_completion_20261219/conditional_bridge_20261219/bridge.py"
)
BRIDGE_IDENTITY = {
    "bytes": 10654,
    "sha256": "05bf07e34c63ddc4583f20bc0c2dee7f0b8b5ff4e7e5a5a0614cf325cd9b13cf",
}
ALPHABET = "ab "
CASES = (("_a_", "bab"), ("a__", "abb"), ("_ b_", "a bb"), ("__a__", "abaab"))
SEED = 20261220
EPSILON = 1e-5
ATOL = 2e-9
RTOL = 1e-6


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError("cannot load qualified source")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def independent_softmax(logits):
    weights = np.exp(logits - np.max(logits, axis=1)[:, None])
    return weights / np.sum(weights, axis=1)[:, None]


def enumerate_reference(logits, mask, target):
    """Enumerate every legal string without using the implementation topology."""
    probability = independent_softmax(logits)
    k, s = len(ALPHABET), len(ALPHABET) + 1
    symbols = {char: index for index, char in enumerate(ALPHABET)}
    holes = mask.count("_")
    if holes == 0 or len(mask) != len(target):
        raise ValueError("artificial reference needs a paired nonempty-hole mask")
    choices = [tuple(char for char in ALPHABET if char != " ")
               if char == "_" else (char,) for char in mask]
    paths = []
    for characters in itertools.product(*choices):
        counts = np.zeros_like(logits)
        mass, a, b = 1.0, k, k
        for char in characters:
            token = symbols[char]
            row = a * s + b
            mass *= float(probability[row, token])
            counts[row, token] += 1.0
            a, b = b, token
        reward = sum(char == wanted for char, wanted, known in zip(characters, target, mask)
                     if known == "_") / holes
        paths.append((mass, reward, counts))
    partition = math.fsum(mass for mass, _, _ in paths)
    mean = math.fsum(mass * reward for mass, reward, _ in paths) / partition
    expected_counts = np.zeros_like(logits)
    reward_counts = np.zeros_like(logits)
    gradient = np.zeros_like(logits)
    for mass, reward, counts in paths:
        conditional_mass = mass / partition
        expected_counts += conditional_mass * counts
        reward_counts += conditional_mass * reward * counts
        # This is a per-path log-probability score, before averaging. It also
        # covers outgoing symbols excluded by the public mask.
        score = counts - probability * np.sum(counts, axis=1)[:, None]
        gradient += conditional_mass * (reward - mean) * score
    return {
        "partition": partition,
        "mean": mean,
        "expected_counts": expected_counts,
        "reward_counts": reward_counts,
        "gradient": gradient,
        "path_count": len(paths),
    }


def reference_loss(logits, character_fee):
    return -math.fsum(
        enumerate_reference(logits, mask, target)["mean"] - character_fee * len(mask)
        for mask, target in CASES
    ) / len(CASES)


def check_close(actual, expected):
    np.testing.assert_allclose(actual, expected, atol=ATOL, rtol=RTOL)
    return float(np.max(np.abs(np.asarray(actual) - np.asarray(expected))))


def qualify(bridge, core):
    logits = np.random.default_rng(SEED).normal(0.0, 0.7, size=(16, 3))
    probability = bridge.probabilities(logits)
    check_close(probability, independent_softmax(logits))
    topologies = [bridge.Topology(mask, ALPHABET) for mask, _ in CASES]
    targets = [target for _, target in CASES]
    references, contexts = [], []
    omitted_row_normalizer_error = 0.0
    omitted_partition_derivative_error = 0.0
    for (mask, target), topology in zip(CASES, topologies):
        reference = enumerate_reference(logits, mask, target)
        result = core.conditional_reward_moments(
            probability, topology, core.accuracy_rewards(topology, target)
        )
        covariance_counts = result.reward_counts - result.mean * result.expected_counts
        full_gradient = covariance_counts - probability * covariance_counts.sum(axis=1, keepdims=True)
        no_partition = result.reward_counts - probability * result.reward_counts.sum(axis=1, keepdims=True)
        omitted_row_normalizer_error = max(
            omitted_row_normalizer_error,
            float(np.max(np.abs(covariance_counts - reference["gradient"]))),
        )
        omitted_partition_derivative_error = max(
            omitted_partition_derivative_error,
            float(np.max(np.abs(no_partition - reference["gradient"]))),
        )
        contexts.append({
            "mask": mask,
            "target": target,
            "enumerated_paths": reference["path_count"],
            "mean_absolute_error": check_close(result.mean, reference["mean"]),
            "expected_counts_max_absolute_error": check_close(
                result.expected_counts, reference["expected_counts"]
            ),
            "reward_counts_max_absolute_error": check_close(
                result.reward_counts, reference["reward_counts"]
            ),
            "full_logit_gradient_max_absolute_error": check_close(
                full_gradient, reference["gradient"]
            ),
        })
        references.append(reference)
    if omitted_row_normalizer_error <= 1e-6 or omitted_partition_derivative_error <= 1e-6:
        raise AssertionError("artificial fixtures do not expose both omitted-normalizer defects")

    fee = 1.0 / 256.0
    loss, analytic, means = core.affine_objective(probability, topologies, targets, fee)
    direct_gradient = -sum(row["gradient"] for row in references) / len(references)
    check_close(means, [row["mean"] for row in references])
    loss_error = check_close(loss, reference_loss(logits, fee))
    enumeration_gradient_error = check_close(analytic, direct_gradient)
    numeric = np.zeros_like(logits)
    for coordinate in np.ndindex(logits.shape):
        upper, lower = logits.copy(), logits.copy()
        upper[coordinate] += EPSILON
        lower[coordinate] -= EPSILON
        numeric[coordinate] = (
            reference_loss(upper, fee) - reference_loss(lower, fee)
        ) / (2.0 * EPSILON)
    difference_error = check_close(analytic, numeric)
    normalizer_row_sum_error = check_close(analytic.sum(axis=1), np.zeros(logits.shape[0]))

    # A path-independent total reward must leave the conditional law's gradient
    # zero even when the public event has nonunit probability.
    topology = topologies[0]
    constant_rewards = [np.zeros(layer.token.size) for layer in topology.layers]
    constant_rewards[0].fill(1.25)
    constant = core.conditional_reward_moments(probability, topology, constant_rewards)
    check_close(constant.mean, 1.25)
    constant_counts_error = check_close(constant.reward_counts, 1.25 * constant.expected_counts)
    constant_covariance = constant.reward_counts - constant.mean * constant.expected_counts
    constant_gradient = constant_covariance - probability * constant_covariance.sum(axis=1, keepdims=True)
    constant_gradient_error = check_close(constant_gradient, np.zeros_like(probability))

    zero_fee_loss, zero_fee_gradient, zero_fee_means = core.affine_objective(
        probability, topologies, targets, 0.0
    )
    larger_fee_loss, larger_fee_gradient, larger_fee_means = core.affine_objective(
        probability, topologies, targets, 1.0 / 64.0
    )
    np.testing.assert_array_equal(zero_fee_gradient, analytic)
    np.testing.assert_array_equal(larger_fee_gradient, analytic)
    np.testing.assert_array_equal(zero_fee_means, means)
    np.testing.assert_array_equal(larger_fee_means, means)
    expected_fee_shift = math.fsum(len(mask) for mask, _ in CASES) / (64.0 * len(CASES))
    fee_shift_error = check_close(larger_fee_loss - zero_fee_loss, expected_fee_shift)

    zero_hole = bridge.Topology("ab ", ALPHABET)
    rejected = 0
    for operation in (
        lambda: core.accuracy_rewards(zero_hole, "ab "),
        lambda: core.affine_objective(probability, [zero_hole], ["ab "]),
    ):
        try:
            operation()
        except ValueError:
            rejected += 1
        else:
            raise AssertionError("zero-hole task was not rejected")

    return {
        "fixture": {"alphabet": ALPHABET, "seed": SEED, "shape": list(logits.shape)},
        "contexts": contexts,
        "enumerated_paths": sum(row["path_count"] for row in references),
        "finite_difference_coordinates": int(logits.size),
        "finite_difference_step": EPSILON,
        "gradient_atol": ATOL,
        "gradient_rtol": RTOL,
        "loss_absolute_error": loss_error,
        "enumeration_gradient_max_absolute_error": enumeration_gradient_error,
        "finite_difference_max_absolute_error": difference_error,
        "logit_row_sum_max_absolute_error": normalizer_row_sum_error,
        "constant_reward_counts_max_absolute_error": constant_counts_error,
        "constant_reward_gradient_max_absolute_error": constant_gradient_error,
        "constant_fee_value_shift_absolute_error": fee_shift_error,
        "constant_fee_gradient_bitwise_unchanged": True,
        "omitted_row_normalizer_max_absolute_error": omitted_row_normalizer_error,
        "omitted_partition_derivative_max_absolute_error": omitted_partition_derivative_error,
        "zero_hole_rejections": rejected,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("new qualification output path required")
    root = Path(__file__).resolve().parent
    sources = {
        "affine_objective.py": root / "affine_objective.py",
        "test_affine_objective.py": Path(__file__).resolve(),
        "bridge.py": args.repo_root.resolve() / BRIDGE_RELATIVE,
    }
    wall, cpu = time.perf_counter(), time.process_time()
    result = {
        "schema": "hepta.ndu.affine-objective-qualification.v1",
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "passed": False,
        "source_identities": {},
        "environment": {"python": platform.python_version(), "numpy": np.__version__},
        "real_dataset_reads": 0,
        "model_checkpoint_reads": 0,
        "training_steps": 0,
        "model_generation_calls": 0,
        "cloud_calls": 0,
    }
    try:
        result["source_identities"] = {name: identity(path) for name, path in sources.items()}
        if result["source_identities"]["bridge.py"] != BRIDGE_IDENTITY:
            raise ValueError("frozen bridge identity mismatch before import")
        bridge = load_module("affine_qualification_frozen_bridge", sources["bridge.py"])
        core = load_module("affine_qualification_core", sources["affine_objective.py"])
        result["checks"] = qualify(bridge, core)
        after = {name: identity(path) for name, path in sources.items()}
        if after != result["source_identities"]:
            raise ValueError("source changed during qualification")
        result["source_unchanged_during_execution"] = True
        result["passed"] = True
    except Exception as error:
        result["error"] = {"type": type(error).__name__, "message": str(error)}
    result["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
    result["wall_seconds"] = time.perf_counter() - wall
    result["cpu_seconds"] = time.process_time() - cpu
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"passed": result["passed"], "schema": result["schema"]}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
