#!/usr/bin/env python3
"""Exact fixed-feature information-value experiment; no model or payment authority."""

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import random
import time


def eye(n):
    return [[F(i == j) for j in range(n)] for i in range(n)]


def transpose(a):
    return [list(row) for row in zip(*a)]


def add(a, b):
    return [[x + y for x, y in zip(ar, br)] for ar, br in zip(a, b)]


def scale(a, value):
    return [[x * value for x in row] for row in a]


def multiply(a, b):
    bt = transpose(b)
    return [[sum((x * y for x, y in zip(row, col)), F(0)) for col in bt] for row in a]


def vector(a, x):
    return [sum((p * q for p, q in zip(row, x)), F(0)) for row in a]


def dot(a, b):
    return sum((x * y for x, y in zip(a, b)), F(0))


def outer(a, b):
    return [[x * y for y in b] for x in a]


def inverse(a):
    n = len(a)
    work = [list(row) + unit for row, unit in zip(a, eye(n))]
    for col in range(n):
        pivot = next((i for i in range(col, n) if work[i][col]), None)
        if pivot is None:
            raise ValueError("singular exact matrix")
        work[col], work[pivot] = work[pivot], work[col]
        factor = work[col][col]
        work[col] = [x / factor for x in work[col]]
        for row in range(n):
            if row == col:
                continue
            factor = work[row][col]
            work[row] = [x - factor * y for x, y in zip(work[row], work[col])]
    return [row[n:] for row in work]


def trace(a):
    return sum((row[i] for i, row in enumerate(a)), F(0))


def risk(covariance, target):
    return trace(multiply(target, covariance))


def update(mean, covariance, item):
    x, y, noise = item
    assert noise > 0
    v = vector(covariance, x)
    denominator = noise + dot(x, v)
    assert denominator > 0
    residual = y - dot(x, mean)
    next_mean = [m + vi * residual / denominator for m, vi in zip(mean, v)]
    next_covariance = add(covariance, scale(outer(v, v), -1 / denominator))
    return next_mean, next_covariance


def batch(prior_mean, prior_covariance, rows):
    precision = inverse(prior_covariance)
    rhs = vector(precision, prior_mean)
    for x, y, noise in rows:
        precision = add(precision, scale(outer(x, x), 1 / noise))
        rhs = [h + xi * y / noise for h, xi in zip(rhs, x)]
    covariance = inverse(precision)
    return vector(covariance, rhs), covariance


def linear_error_covariance(prior_covariance, rows, posterior_covariance):
    """Compute actual error via prior and fresh-noise propagation, independently."""
    x = [row[0] for row in rows]
    n = len(rows)
    noise_covariance = [[rows[i][2] if i == j else F(0) for j in range(n)] for i in range(n)]
    inverse_noise = [[1 / rows[i][2] if i == j else F(0) for j in range(n)] for i in range(n)]
    gain = multiply(multiply(posterior_covariance, transpose(x)), inverse_noise)
    residual = add(eye(len(prior_covariance)), scale(multiply(gain, x), F(-1)))
    return add(
        multiply(multiply(residual, prior_covariance), transpose(residual)),
        multiply(multiply(gain, noise_covariance), transpose(gain)),
    )


def encode(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, list):
        return [encode(item) for item in value]
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    return value


def make_case(seed):
    rng = random.Random(seed)
    dimension = 1 + seed % 4
    a = [[F(rng.randint(-2, 2), 3) for _ in range(dimension)] for _ in range(dimension)]
    prior_covariance = add(multiply(a, transpose(a)), eye(dimension))
    prior_mean = [F(rng.randint(-3, 3), 2) for _ in range(dimension)]
    targets = []
    for _ in range(3):
        z = [F(rng.randint(-2, 2), 2) for _ in range(dimension)]
        targets.append(add(outer(z, z), scale(eye(dimension), F(1, dimension))))
    rows = []
    for _ in range(8):
        x = [F(rng.randint(-3, 3), 2) for _ in range(dimension)]
        y = F(rng.randint(-5, 5), 3)
        noise = F(rng.randint(1, 4), 2)
        rows.append((x, y, noise))
    return prior_mean, prior_covariance, targets, rows


def case(seed):
    prior_mean, prior_covariance, targets, rows = make_case(seed)
    mean, covariance = prior_mean, prior_covariance
    steps = []
    for number, item in enumerate(rows, 1):
        x, _, noise = item
        old_covariance = covariance
        mean, covariance = update(mean, covariance, item)
        joint_mean, joint_covariance = batch(prior_mean, prior_covariance, rows[:number])
        assert mean == joint_mean
        assert covariance == joint_covariance
        assert covariance == transpose(covariance)
        v = vector(old_covariance, x)
        gains = []
        for target in targets:
            measured = risk(old_covariance, target) - risk(covariance, target)
            derived = dot(v, vector(target, v)) / (noise + dot(x, v))
            assert measured == derived and measured >= 0
            gains.append(measured)
        steps.append({"prefix": number, "risk_gains": gains})
    actual_error = linear_error_covariance(prior_covariance, rows, covariance)
    assert actual_error == covariance
    for target in targets:
        assert trace(multiply(target, actual_error)) == risk(covariance, target)
    orders = [list(reversed(rows)), list(rows)]
    random.Random(seed + 10000).shuffle(orders[1])
    for order in orders:
        permuted_mean, permuted_covariance = prior_mean, prior_covariance
        for item in order:
            permuted_mean, permuted_covariance = update(permuted_mean, permuted_covariance, item)
        assert (permuted_mean, permuted_covariance) == (mean, covariance)
    return {
        "seed": seed,
        "dimension": len(mean),
        "steps": steps,
        "final_mean": mean,
        "final_covariance": covariance,
        "target_risks": [risk(covariance, target) for target in targets],
        "batch_prefix_checks": 8,
        "independent_error_covariance_checks": 1,
        "permutation_replays_same_observations": 2,
    }


def counterexamples():
    mean, covariance = update([F(0)], [[F(1)]], ([F(1)], F(2), F(1)))
    assert mean == [F(1)] and covariance == [[F(1, 2)]]
    _, fake_covariance = update(mean, covariance, ([F(1)], F(2), F(1)))
    fake_gain = F(2, 3)
    fake_actual_risk = (1 - fake_gain) ** 2 + fake_gain ** 2
    assert fake_covariance == [[F(1, 3)]]
    assert fake_actual_risk == F(5, 9) > F(1, 2)
    independent_actual_risk = (1 - 2 * F(1, 3)) ** 2 + 2 * F(1, 3) ** 2
    assert independent_actual_risk == F(1, 3)

    seen = {}
    original = ([F(1)], F(2), F(1))
    accepted = []
    for exposure, item in [("same-original-exposure", original)] * 2:
        if exposure in seen:
            assert seen[exposure] == item
            continue
        seen[exposure] = item
        accepted.append(item)
    deduplicated = batch([F(0)], [[F(1)]], accepted)
    assert deduplicated == (mean, covariance)

    target = [[F(0), F(0)], [F(0), F(1)]]
    current_mean, current_covariance = [F(0), F(0)], eye(2)
    for _ in range(64):
        current_mean, current_covariance = update(
            current_mean, current_covariance, ([F(1), F(0)], F(0), F(1))
        )
        assert risk(current_covariance, target) == 1

    def heterogeneous(a_count, b_count):
        fitted = F(a_count - b_count, a_count + b_count)
        b_loss = (fitted + 1) ** 2
        pooled = (a_count * (fitted - 1) ** 2 + b_count * b_loss) / (a_count + b_count)
        return pooled, b_loss

    balanced = heterogeneous(1, 1)
    imbalanced = heterogeneous(9, 1)
    assert balanced == (F(1), F(1))
    assert imbalanced == (F(9, 25), F(81, 25))
    assert imbalanced[0] < balanced[0] and imbalanced[1] > balanced[1]
    realized_before, realized_after = F(0), mean[0] ** 2
    assert realized_after == 1 > realized_before

    horizon, full_cost = F(10), F(1, 10)
    marginal = []
    for n in range(64):
        old_risk = batch([F(0)], [[F(1)]], [([F(1)], F(0), F(1))] * n)[1][0][0]
        new_risk = batch([F(0)], [[F(1)]], [([F(1)], F(0), F(1))] * (n + 1))[1][0][0]
        gain = old_risk - new_risk
        assert gain == F(1, (n + 1) * (n + 2))
        marginal.append(horizon * gain - full_cost)
    assert marginal[0] > 0 and marginal[-1] < 0
    return {
        "duplicate_exposure": {
            "correct_risk": F(1, 2), "false_report": F(1, 3),
            "false_actual_risk": fake_actual_risk, "fresh_two_measurement_risk": independent_actual_risk,
            "deduplicated_observations": len(accepted),
        },
        "missing_direction": {"independent_measurements": 64, "target_risk": F(1)},
        "heterogeneous_sources": {"balanced": list(balanced), "imbalanced": list(imbalanced)},
        "realized_single_sample": {"before": realized_before, "after": realized_after},
        "complete_cost": {"horizon": horizon, "cost_per_observation": full_cost, "net_values": marginal},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    started = time.monotonic()
    cases = [case(seed) for seed in range(64)]
    result = {
        "schema": "hepta.cell.information-value.exact-reference.v1",
        "models": 64, "primary_rank_one_updates": 512,
        "stratum_decrement_checks": 1536, "batch_prefix_checks": 512,
        "independent_error_covariance_checks": 64, "permutation_replays_same_data": 128,
        "cases": cases, "counterexamples": counterexamples(),
        "real_user_trajectories": 0, "external_model_calls": 0,
        "production_adoptions": 0, "payments": 0,
    }
    canonical = json.dumps(encode(result), sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    with args.output.open("xb") as stream:
        stream.write(canonical)
    summary = {key: value for key, value in result.items() if key not in ("cases", "counterexamples")}
    summary.update(canonical_sha256=hashlib.sha256(canonical).hexdigest(), bytes=len(canonical), elapsed_seconds=time.monotonic()-started)
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
