"""Independent probabilities, rational path enumeration and direct CE witnesses."""

import argparse
from fractions import Fraction
import hashlib
import itertools
import json
import math
from pathlib import Path
import time

import mpmath as mp
import numpy as np

import numeric_transfer_bound as bounds


def mp_softmax(logits):
    exponentials = [mp.exp(mp.mpf(float(x))) for x in logits]
    return [x / mp.fsum(exponentials) for x in exponentials]


def mp_tv(p, q):
    return mp.fsum(abs(a - b) for a, b in zip(p, q)) / 2


def mp_ce(p, rewards, eta):
    return -mp.log(mp.fsum(a * mp.exp(-eta * r) for a, r in zip(p, rewards))) / eta


def close(actual, expected, tolerance=2e-13):
    expected = float(expected)
    if abs(actual - expected) > tolerance * abs(expected) + 1e-130:
        raise AssertionError((actual, expected))


def rational_law(tree, depth):
    result = []
    for trace in itertools.product((0, 1), repeat=depth):
        probability = Fraction(1)
        for level, outcome in enumerate(trace):
            p0 = tree[trace[:level]]
            probability *= p0 if outcome == 0 else 1 - p0
        result.append(probability)
    return result


def binary_hepta_law(model):
    result = []
    for i in range(2):
        p0, root = model["p0"][i], model["root"][i]
        result.append(p0 * root[0])
        for j in range(2):
            prefix = p0 * root[1] * model["pt"][i, j]
            result.extend((prefix * (1 - model["ct"][i, j]), prefix * model["ct"][i, j]))
        result.append(p0 * root[2] * (1 - model["ci"][i]))
        result.extend(p0 * root[2] * model["ci"][i] * model["pit"][i, j] for j in range(2))
    return np.array(result)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    started, checks = time.monotonic(), {}
    rng = np.random.default_rng(2026122706)
    mp.mp.dps = 160
    worst_softmax_slack, max_sharp_error = 0.0, 0.0
    for _ in range(400):
        width = int(rng.integers(2, 12))
        x, difference = rng.normal(size=width) * 5, rng.normal(size=width) * 3
        y = x + difference
        actual = mp_tv(mp_softmax(x), mp_softmax(y))
        bound = bounds.softmax_logit_pair(x, y)["ideal_softmax_tv_bound"]
        assert float(actual) <= bound + 3e-14
        worst_softmax_slack = max(worst_softmax_slack, float(actual) - bound)
    for oscillation in (0.0, 1e-12, 1e-5, 0.01, 0.5, 2.0, 10.0, 100.0):
        x = np.array([oscillation / 4, -oscillation / 4])
        y = -x
        truth = mp_tv(mp_softmax(x), mp_softmax(y))
        result = bounds.softmax_oscillation_tv(oscillation)
        close(result, truth)
        max_sharp_error = max(max_sharp_error, abs(result - float(truth)))
    checks["softmax_sharpness_and_random_pairs"] = {"passed": True, "random_pairs": 400,
        "sharp_witnesses": 8, "maximum_sharp_absolute_error": max_sharp_error,
        "maximum_observed_bound_violation": worst_softmax_slack}

    for error in (0.0, 1e-12, 0.01, 0.5, 2.0, 20.0):
        half = mp.mpf(error) / 2
        truth = 1 / (1 + mp.exp(-half)) - 1 / (1 + mp.exp(half))
        close(bounds.bernoulli_logit_tv(error), truth)
    unknown = bounds.softmax_logit_pair([0, 0], [0, 0])
    assert unknown["sampled_pmf_tv_bound"] is None
    rounded = bounds.softmax_logit_pair([0, 0], [0, 0], arithmetic_tv_a=0, arithmetic_tv_b=0.01)
    assert rounded["sampled_pmf_tv_bound"] == 0.01
    checks["bernoulli_and_unknown_rounding_residuals"] = {"passed": True, "sharp_witnesses": 6,
        "negative_example": "Identical ideal logits have TV zero; rounded PMFs (.5,.5) and (.51,.49) have TV .01."}

    rational_cases = 0
    for depth in range(1, 5):
        for _ in range(40):
            p, q, step = {}, {}, []
            for level in range(depth):
                differences = []
                for prefix in itertools.product((0, 1), repeat=level):
                    p[prefix], q[prefix] = (Fraction(int(rng.integers(0, 101)), 100) for _ in range(2))
                    differences.append(abs(p[prefix] - q[prefix]))
                step.append(max(differences))
            actual = sum(abs(a - b) for a, b in zip(rational_law(p, depth), rational_law(q, depth))) / 2
            exact_bound = 1 - math.prod(1 - value for value in step)
            assert actual <= exact_bound
            close(bounds.conditional_path_tv(step), exact_bound)
            rational_cases += 1
    deltas = [Fraction(1, 10), Fraction(1, 4), Fraction(1, 3), Fraction(2, 5)]
    p = {prefix: Fraction(1) for level in range(4) for prefix in itertools.product((0, 1), repeat=level)}
    q = {prefix: 1 - deltas[level] for level in range(4) for prefix in itertools.product((0, 1), repeat=level)}
    actual = sum(abs(a - b) for a, b in zip(rational_law(p, 4), rational_law(q, 4))) / 2
    assert actual == 1 - math.prod(1 - value for value in deltas)
    # A visited prefix can look exact while the unobserved legal prefix differs.
    p = {(): Fraction(1, 2), (0,): Fraction(1), (1,): Fraction(1)}
    q = {(): Fraction(1, 2), (0,): Fraction(1), (1,): Fraction(0)}
    unseen_tv = sum(abs(a - b) for a, b in zip(rational_law(p, 2), rational_law(q, 2))) / 2
    assert unseen_tv == Fraction(1, 2) and p[(0,)] == q[(0,)]
    checks["conditional_path_coupling"] = {"passed": True, "exact_rational_cases": rational_cases,
        "sharp_witness_tv": float(actual), "incomplete_prefix_coverage_counterexample_tv": float(unseen_tv)}

    for _ in range(100):
        def model():
            return {"p0": rng.dirichlet(np.ones(2)), "root": rng.dirichlet(np.ones(3), 2),
                    "pt": rng.dirichlet(np.ones(2), 2), "pit": rng.dirichlet(np.ones(2), 2),
                    "ct": rng.random((2, 2)), "ci": rng.random(2)}
        a, b = model(), model()
        tv = lambda u, v: np.abs(u - v).sum(axis=-1) / 2
        supplied = [tv(a["p0"], b["p0"]), tv(a["root"], b["root"]).max(),
                    tv(a["pt"], b["pt"]).max(), np.abs(a["ct"] - b["ct"]).max(),
                    np.abs(a["ci"] - b["ci"]).max(), tv(a["pit"], b["pit"]).max()]
        assert tv(binary_hepta_law(a), binary_hepta_law(b)) <= bounds.hepta_path_tv(*supplied) + 1e-14
    checks["branch_specific_hepta_coupling"] = {"passed": True, "complete_16_leaf_cases": 100}

    for epsilon in (0.0, 1e-12, 0.01, 0.1, 0.5, 1.0):
        e = mp.mpf(epsilon)
        truth = abs(mp.mpf(1) ** 2 - (1 - e) ** 2)
        close(bounds.weighted_quality_error(epsilon), truth)
    for _ in range(500):
        target, image_a, positive_weights = rng.random((3, 64))
        epsilon = float(rng.random())
        image_b = np.clip(image_a + rng.uniform(-epsilon, epsilon, 64), 0, 1)
        weights = 1 + 3 * target
        qa = 1 - float(np.dot(weights, (image_a - target) ** 2) / weights.sum())
        qb = 1 - float(np.dot(weights, (image_b - target) ** 2) / weights.sum())
        assert abs(qa - qb) <= bounds.weighted_quality_error(epsilon) + 1e-14
    checks["weighted_pixel_quality"] = {"passed": True, "random_64_pixel_cases": 500, "sharp_witnesses": 6}

    max_relative_error, witnesses = 0.0, 0
    for eta, span, delta, relative_epsilon in itertools.product(
            (1e-8, 0.2, 2.0, 1000.0), (0.01, 1.09, 5.0),
            (0.0, 1e-80, 1e-12, 0.01, 0.5, 1.0), (0.0, 1e-12, 0.1, 0.5, 1.0)):
        epsilon = span * relative_epsilon
        e, d, width, error = (mp.mpf(value) for value in (eta, delta, span, epsilon))
        p, q = [mp.mpf(1), mp.mpf(0)], [1 - d, d]
        reward_a, reward_b = [width, mp.mpf(0)], [width - error, mp.mpf(0)]
        truth = abs(mp_ce(p, reward_a, e) - mp_ce(q, reward_b, e))
        result = bounds.entropic_joint_modulus(delta, epsilon, eta, span)
        close(result, truth)
        if float(truth) > 1e-120:
            max_relative_error = max(max_relative_error, abs(result - float(truth)) / float(truth))
        if epsilon == 0:
            close(bounds.entropic_tv_modulus(delta, eta, span), truth)
        witnesses += 1
    for _ in range(500):
        count = int(rng.integers(2, 12))
        p, q = rng.dirichlet(np.ones(count)), rng.dirichlet(np.ones(count))
        span, eta, epsilon = 1.09, 2.0, float(rng.random())
        reward_a = rng.uniform(-0.09, 1.0, count)
        reward_b = np.clip(reward_a + rng.uniform(-epsilon, epsilon, count), -0.09, 1.0)
        ce_a, ce_b = (-math.log(float(np.dot(law, np.exp(-eta * rewards)))) / eta
                      for law, rewards in ((p, reward_a), (q, reward_b)))
        delta, actual_reward_error = np.abs(p - q).sum() / 2, np.abs(reward_a - reward_b).max()
        bound = bounds.entropic_joint_modulus(delta, actual_reward_error, eta, span)
        assert abs(ce_a - ce_b) <= bound + 2e-14
        assert bound <= actual_reward_error + bounds.entropic_tv_modulus(delta, eta, span) + 2e-14
    checks["entropic_joint_sharp_modulus"] = {"passed": True, "independent_high_precision_witnesses": witnesses,
        "random_distributions_and_rewards": 500, "maximum_relative_error": max_relative_error,
        "mpmath_decimal_precision": mp.mp.dps}

    report = bounds.root_ce_transfer_bound([1e-5, 2e-5, 3e-5, 4e-5], 1e-5)
    assert report["shared_reward_interval"] == [-0.09, 1.0] and report["reward_span"] == 1.09
    assert report["joint_ce_bound"] <= report["additive_ce_bound"]
    assert report["hia_backend_measured"] is False and report["is_outward_rounded_certificate"] is False
    rejected = 0
    for callback in (lambda: bounds.softmax_oscillation_tv(-1), lambda: bounds.conditional_path_tv([1.1]),
                     lambda: bounds.weighted_quality_error(1.1), lambda: bounds.entropic_joint_modulus(0.2, 0.1, 0, 1),
                     lambda: bounds.softmax_logit_pair([0, math.nan], [0, 1])):
        try:
            callback()
        except ValueError:
            rejected += 1
    assert rejected == 5
    checks["registered_profile_and_input_rejection"] = {"passed": True, "invalid_cases_rejected": rejected,
        "synthetic_composition_example": report}
    receipt = {"schema": "hepta.numeric-transfer.qualification.v1", "passed": True, "checks": checks,
               "check_groups": len(checks), "wall_seconds": time.monotonic() - started,
               "source_sha256": {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                                 for name in ("numeric_transfer_bound.py", "qualify_numeric_transfer.py")},
               "data_scope": "Synthetic/rational laws only; no train/test/MNIST data or HIA/F32 backend measured",
               "numpy_version": np.__version__, "mpmath_version": mp.__version__}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
