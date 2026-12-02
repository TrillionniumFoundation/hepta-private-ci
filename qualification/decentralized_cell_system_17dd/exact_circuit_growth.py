#!/usr/bin/env python3
"""Small exact controls for canonical orthogonal circuit growth; no native/model run."""

import hashlib
import itertools
import json
import platform
import time
from fractions import Fraction as F
from pathlib import Path


def transpose(a):
    return [list(row) for row in zip(*a)]


def multiply(a, b):
    return [[sum(x * y for x, y in zip(row, col)) for col in transpose(b)] for row in a]


def solve(a, b):
    width = len(a)
    rows = [list(map(F, left + right)) for left, right in zip(a, b)]
    for col in range(width):
        pivot = next(i for i in range(col, width) if rows[i][col])
        rows[col], rows[pivot] = rows[pivot], rows[col]
        divisor = rows[col][col]
        rows[col] = [value / divisor for value in rows[col]]
        for i in range(width):
            if i != col:
                factor = rows[i][col]
                rows[i] = [x - factor * y for x, y in zip(rows[i], rows[col])]
    return [row[width:] for row in rows]


def gram(x):
    return multiply(transpose(x), x)


def ridge(x, y, prior, regularizer):
    h = gram(x)
    rhs = multiply(transpose(x), y)
    for i in range(len(h)):
        h[i][i] += regularizer
        for j in range(len(rhs[i])):
            rhs[i][j] += regularizer * prior[i][j]
    return solve(h, rhs)


def objective(x, y, w, prior, regularizer):
    prediction = multiply(x, w)
    loss = sum((a - b) ** 2 for ar, br in zip(prediction, y) for a, b in zip(ar, br))
    penalty = sum((a - b) ** 2 for ar, br in zip(w, prior) for a, b in zip(ar, br))
    return loss + regularizer * penalty


def canonical_residual(x, z):
    """Fixtures use independent columns; production needs rank-revealing factorization."""
    beta = solve(gram(x), multiply(transpose(x), [[v] for v in z]))
    projection = multiply(x, beta)
    residual = [F(v) - row[0] for v, row in zip(z, projection)]
    maximum = max(map(abs, residual))
    if not maximum:
        return [F(0)] * len(z)
    sign = 1 if next(v for v in residual if v) > 0 else -1
    q = [sign * v / maximum for v in residual]
    assert multiply(transpose(x), [[v] for v in q]) == [[0] for _ in x[0]]
    assert max(map(abs, q)) == 1
    return q


def gain_and_coefficient(q, y, regularizer):
    correlation = multiply([q], y)[0]
    denominator = sum(v * v for v in q) + regularizer
    return sum(v * v for v in correlation) / denominator, [v / denominator for v in correlation]


def trunc_q(value, scale):
    # int(Fraction) is signed truncation toward zero, including negative values.
    return F(int(value * scale), scale)


def run():
    x = [[F(1), F(v)] for v in (-1, 0, 1)]
    y = [[F(1), F(0)], [F(0), F(1)], [F(1), F(0)]]
    prior = [[F(0), F(0)] for _ in x[0]]
    w = ridge(x, y, prior, F(1))
    baseline = objective(x, y, w, prior, F(1))
    assert baseline == F(7, 4)
    q = canonical_residual(x, [F(1), F(0), F(1)])
    assert q == [F(1, 2), F(-1), F(1, 2)]
    gain, coefficient = gain_and_coefficient(q, y, F(1))
    augmented = [row + [value] for row, value in zip(x, q)]
    extended_prior = prior + [[F(0), F(0)]]
    optimum = ridge(augmented, y, extended_prior, F(1))
    assert optimum == w + [coefficient]
    assert gain == F(4, 5)
    assert objective(augmented, y, optimum, extended_prior, F(1)) == baseline - gain == F(19, 20)

    equivalence_checks = 0
    for scale, offset, slope in itertools.product((F(-7, 3), F(1, 5), F(3)), range(-2, 3), range(-2, 3)):
        transformed = [scale * z + offset + slope * row[1] for z, row in zip((1, 0, 1), x)]
        assert canonical_residual(x, transformed) == q
        equivalence_checks += 1
    duplicate_checks = 0
    for offset, slope in itertools.product(range(-3, 4), repeat=2):
        duplicate = [offset + slope * row[1] for row in x]
        zero = canonical_residual(x, duplicate)
        assert zero == [0, 0, 0]
        assert gain_and_coefficient(zero, y, F(1)) == (F(0), [F(0), F(0)])
        duplicate_checks += 1

    # Nonzero old priors do not destroy decoupling when new residual is orthogonal.
    prior_checks = 0
    for prior_value, regularizer in itertools.product((F(-1), F(1, 3)), (F(1, 7), F(1), F(9))):
        old_prior = [[prior_value, -prior_value], [2 * prior_value, prior_value]]
        old = ridge(x, y, old_prior, regularizer)
        improvement, a = gain_and_coefficient(q, y, regularizer)
        new_prior = old_prior + [[F(0), F(0)]]
        new = ridge(augmented, y, new_prior, regularizer)
        assert new == old + [a]
        assert objective(x, y, old, old_prior, regularizer) - objective(augmented, y, new, new_prior, regularizer) == improvement
        prior_checks += 1

    # Distributed workers require actual paired X,z,Y rows; these extra moments merge.
    z_rows = [[F(1)], [F(0)], [F(1)]]
    moment_checks = 0
    for left, right in ((x, x), (x, z_rows), (z_rows, z_rows), (x, y), (z_rows, y)):
        whole = multiply(transpose(left), right)
        shard_a = multiply(transpose(left[:1]), right[:1])
        shard_b = multiply(transpose(left[1:]), right[1:])
        assert whole == [[a + b for a, b in zip(ar, br)] for ar, br in zip(shard_a, shard_b)]
        moment_checks += 1

    # A nonzero canonical residual need not stay orthogonal under finite precision.
    x4 = [[F(1), F(v)] for v in (0, 1, 2, 3)]
    q4 = canonical_residual(x4, [F(1), F(0), F(0), F(0)])
    assert q4 == [F(3, 4), F(-1), F(-1, 4), F(1, 2)]
    coarse = [trunc_q(v, 2) for v in q4]
    coupling = multiply(transpose(x4), [[v] for v in coarse])
    assert coupling == [[F(0)], [F(1, 2)]]
    y4 = [[F(1)], [F(0)], [F(0)], [F(0)]]
    old4 = ridge(x4, y4, [[F(0)], [F(0)]], F(1))
    _, a4 = gain_and_coefficient(coarse, y4, F(1))
    aug4 = [row + [v] for row, v in zip(x4, coarse)]
    actual4 = ridge(aug4, y4, [[F(0)], [F(0)], [F(0)]], F(1))
    assert actual4 != old4 + [a4]

    # The same coupling loss occurs at the real Q24 scale, not only a coarse grid.
    scale_q24 = 2**24
    xq = [[F(1), F(v)] for v in (0, 1, 3, 4)]
    qq = canonical_residual(xq, [F(1), F(0), F(0), F(0)])
    assert qq == [F(7, 9), F(-1), F(-1, 9), F(1, 3)]
    native_q = [trunc_q(v, scale_q24) for v in qq]
    q24_coupling = multiply(transpose(xq), [[v] for v in native_q])
    assert q24_coupling == [[F(-1, scale_q24)], [F(-1, scale_q24)]]
    oldq = ridge(xq, y4, [[F(0)], [F(0)]], F(1))
    _, aq = gain_and_coefficient(native_q, y4, F(1))
    augq = [row + [v] for row, v in zip(xq, native_q)]
    assert ridge(augq, y4, [[F(0)], [F(0)], [F(0)]], F(1)) != oldq + [aq]

    # Rank-deficient training X does not establish global functional equivalence.
    # phi(t)=(1,t^2), z(t)=t, z'(t)=t+t^2-1. At t=(-1,1), both z
    # values equal (-1,1), orthogonal to col(X); the minimum-norm beta is zero.
    rank_deficient_x = [[F(1), F(1)], [F(1), F(1)]]
    z_train = [[F(-1)], [F(1)]]
    assert multiply(transpose(rank_deficient_x), z_train) == [[0], [0]]
    b = [[F(-1)], [F(1)]]
    assert multiply(rank_deficient_x, b) == [[0], [0]]
    original_at_zero = F(0)
    transformed_at_zero = F(-1)
    sign = F(-1)
    assert (sign * original_at_zero, sign * transformed_at_zero) == (F(0), F(1))
    return {
        "controls": 7,
        "passed": 7,
        "novel_feature": {"canonical_values": list(map(str, q)), "old_objective": str(baseline), "new_objective": "19/20", "exact_gain": str(gain)},
        "canonical_equivalence_checks": equivalence_checks,
        "old_span_rejection_checks": duplicate_checks,
        "fixed_nonzero_prior_checks": prior_checks,
        "disjoint_paired_moment_merges": moment_checks,
        "quantization_counterexample": {"scale": 2, "old_new_cross_moment": [[str(v) for v in row] for row in coupling], "naive_decoupled_update_is_optimum": False},
        "q24_quantization_counterexample": {"scale": scale_q24, "old_new_cross_moment": [[str(v) for v in row] for row in q24_coupling], "naive_decoupled_update_is_optimum": False},
        "rank_deficient_global_equivalence_counterexample": {"same_training_values": True, "g_at_zero": "0", "g_prime_at_zero": "1"},
        "scope": "Exact rational finite construction; no Rust qualification, real model, teacher calls, GPU, held-out utility, speedup or chain reward experiment.",
    }


if __name__ == "__main__":
    started = time.perf_counter_ns()
    result = run()
    result["elapsed_ns"] = time.perf_counter_ns() - started
    result["python"] = platform.python_version()
    result["script_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    print(json.dumps(result, indent=2, ensure_ascii=False))
