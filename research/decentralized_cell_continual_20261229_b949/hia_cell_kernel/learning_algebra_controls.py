#!/usr/bin/env python3
"""Exact finite algebra controls; no model training or runtime adoption."""
from __future__ import annotations
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import random
import time


def transpose(a):
    return [list(x) for x in zip(*a)]


def product(a, b):
    bt = transpose(b)
    return [[sum((x * y for x, y in zip(row, col)), F(0)) for col in bt] for row in a]


def add(a, b):
    return [[x + y for x, y in zip(ra, rb)] for ra, rb in zip(a, b)]


def neg(a):
    return [[-x for x in row] for row in a]


def eye(n, scale=F(1)):
    return [[scale if i == j else F(0) for j in range(n)] for i in range(n)]


def inverse(a):
    n = len(a)
    assert all(len(row) == n for row in a)
    work = [list(row) + ident for row, ident in zip(a, eye(n))]
    for col in range(n):
        pivot = next(i for i in range(col, n) if work[i][col])
        work[col], work[pivot] = work[pivot], work[col]
        scale = work[col][col]
        work[col] = [x / scale for x in work[col]]
        for row in range(n):
            if row != col:
                scale = work[row][col]
                work[row] = [x - scale * y for x, y in zip(work[row], work[col])]
    assert [row[:n] for row in work] == eye(n)
    return [row[n:] for row in work]


def stats(z, y):
    zt = transpose(z)
    return product(zt, z), product(zt, y)


def solve_stats(g, b, anchor, lam):
    prior = [[lam * x for x in row] for row in anchor]
    return product(inverse(add(g, eye(len(g), lam))), add(b, prior))


def scalar_square_risk(predictions, targets):
    return sum(((p - y) ** 2 for p, y in zip(predictions, targets)), F(0)) / len(targets)


def relu(x):
    return max(F(0), x)


def network(x, w, v):
    return sum((b * relu(a * x) for a, b in zip(w, v)), F(0))


def matrix_records():
    rng = random.Random(2026123003)
    records = []
    for n, p, k, lam in itertools.product((2, 3, 5), (1, 2, 4), (1, 2), (F(1, 4), F(1), F(3, 2))):
        z = [[F(rng.randint(-4, 4), 2) for _ in range(p)] for _ in range(n)]
        y = [[F(rng.randint(-3, 3), 3) for _ in range(k)] for _ in range(n)]
        anchor = [[F(rng.randint(-2, 2), 4) for _ in range(k)] for _ in range(p)]
        g, b = stats(z, y)
        primal = solve_stats(g, b, anchor, lam)
        residual = add(y, neg(product(z, anchor)))
        dual = add(anchor, product(transpose(z), product(inverse(add(product(z, transpose(z)), eye(n, lam))), residual)))
        assert primal == dual
        normal_left = product(add(g, eye(p, lam)), primal)
        normal_right = add(b, [[lam * x for x in row] for row in anchor])
        assert normal_left == normal_right
        split = n // 2
        ga, ba = stats(z[:split], y[:split])
        gb, bb = stats(z[split:], y[split:])
        assert add(ga, gb) == add(gb, ga) == g
        assert add(ba, bb) == add(bb, ba) == b
        assert solve_stats(add(ga, gb), add(ba, bb), anchor, lam) == primal
        remaining = solve_stats(add(g, neg(ga)), add(b, neg(ba)), anchor, lam)
        assert remaining == solve_stats(*stats(z[split:], y[split:]), anchor, lam)
        records.append({"n": n, "p": p, "k": k, "lambda": str(lam), "primal_dual_and_merge_withdrawal": True})
    return records


def structural_records():
    targets = [F(-1), F(1)]
    alias_risk = scalar_square_risk([F(0), F(0)], targets)
    assert alias_risk == 1
    xs = list(itertools.product((F(-1), F(1)), repeat=2))
    ys = [[x * y] for x, y in xs]
    affine = [[x, y, F(1)] for x, y in xs]
    affine_fit = solve_stats(*stats(affine, ys), [[F(0)] for _ in range(3)], F(1))
    assert affine_fit == [[F(0)], [F(0)], [F(0)]]
    affine_risk = scalar_square_risk([row[0] for row in product(affine, affine_fit)], [row[0] for row in ys])
    assert affine_risk == 1
    expanded = [[x, y, F(1), x * y] for x, y in xs]
    expanded_fit = solve_stats(*stats(expanded, ys), [[F(0)] for _ in range(4)], F(1))
    assert expanded_fit == [[F(0)], [F(0)], [F(0)], [F(4, 5)]]
    expanded_risk = scalar_square_risk([row[0] for row in product(expanded, expanded_fit)], [row[0] for row in ys])
    assert expanded_risk == F(1, 25)
    local_1, local_2 = F(1, 2), F(0)
    pooled, averaged, reanchored = F(1, 6), (local_1 + local_2) / 2, local_1 / 5
    assert len({pooled, averaged, reanchored}) == 3
    permutation = []
    for x in (F(-2), F(-1), F(-1, 2), F(0), F(1, 2), F(1), F(2)):
        a = network(x, (F(1), F(-1)), (F(1), F(-1)))
        b = network(x, (F(-1), F(1)), (F(-1), F(1)))
        midpoint = network(x, (F(0), F(0)), (F(0), F(0)))
        assert a == b == x and midpoint == 0
        permutation.append({"input": str(x), "original": str(a), "permuted": str(b), "parameter_average": str(midpoint)})
    features, target = [F(2, 3), F(-5, 4)], [F(1), F(-2)]
    g, b = stats([features + [F(1)]], [target])
    assert [row[-1] for row in g[:-1]] == features
    assert b[-1] == target
    alpha = F(1, 20)
    spent = sum((alpha / (t * (t + 1)) for t in range(1, 101)), F(0))
    assert spent == alpha * F(100, 101)
    return {"alias_minimum_risk": str(alias_risk), "affine_xor_risk": str(affine_risk), "expanded_xor_ridge_risk": str(expanded_risk), "same_statistics_objective": {"global": str(pooled), "local_average": str(averaged), "reanchored": str(reanchored)}, "permutation": permutation, "single_row_statistics_reveal_augmented_features_and_targets": True, "alpha_100_rounds_exact": str(spent)}


def mixture_records():
    records = []
    prior = [F(1, 3)] * 3
    for sequence in itertools.product((0, 1), repeat=6):
        weights = prior[:]
        products = [F(1)] * 3
        mixture_product = F(1)
        history = []
        for t, observation in enumerate(sequence):
            # Every forecast uses only time, expert identity and earlier observations.
            p1 = [F(1 + ((3 * i + t + sum(history)) % 8), 10) for i in range(3)]
            py = [p if observation else 1 - p for p in p1]
            qt = sum((w * p for w, p in zip(weights, py)), F(0))
            assert qt > 0
            mixture_product *= qt
            products = [a * b for a, b in zip(products, py)]
            weights = [w * p / qt for w, p in zip(weights, py)]
            assert sum(weights, F(0)) == 1
            assert mixture_product == sum((a * b for a, b in zip(prior, products)), F(0))
            assert all(mixture_product >= a * b for a, b in zip(prior, products))
            history.append(observation)
        records.append({"sequence": "".join(map(str, sequence)), "mixture_sequence_probability": str(mixture_product), "exact_identity_every_prefix": True})
    return records


def main():
    started = time.perf_counter()
    matrices = matrix_records()
    structure = structural_records()
    mixtures = mixture_records()
    result = {"schema": "hepta.exact-learning-algebra-controls.v1", "seed": 2026123003, "arithmetic": "fractions.Fraction", "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "matrix_cases": matrices, "matrix_case_count": len(matrices), "structural_examples": structure, "mixture_sequences": mixtures, "mixture_sequence_count": len(mixtures), "mixture_prefix_checks": 6 * len(mixtures), "all_assertions_passed": True, "wall_seconds": time.perf_counter() - started, "scope": {"exact_finite_algebra": True, "new_model_training": False, "native_host_execution": False, "trajectory_capture": False, "deployment_or_reward_authority": False, "foundation_model_quality": False}}
    destination = Path(__file__).with_name("LEARNING_ALGEBRA_RESULTS.json")
    destination.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k not in ("matrix_cases", "mixture_sequences")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
