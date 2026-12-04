#!/usr/bin/env python3
"""Exact arithmetic checks of explicitly limited mathematical claims.

This is not a Rust test, an LLM replication, a learner benchmark, a reward
qualification or a timing comparison with backpropagation. The checked
counterexamples use bounded values compatible with the audited Q24 contracts.
"""
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import resource
import time


def trans(a):
    return [list(row) for row in zip(*a)]


def matmul(a, b):
    assert len(a[0]) == len(b)
    return [[sum((x * y for x, y in zip(row, col)), F(0)) for col in zip(*b)] for row in a]


def add(a, b):
    return [[x + y for x, y in zip(ar, br)] for ar, br in zip(a, b)]


def neg(a):
    return [[-x for x in row] for row in a]


def scale(a, c):
    return [[x * c for x in row] for row in a]


def eye(n):
    return [[F(int(i == j)) for j in range(n)] for i in range(n)]


def zeros(m, n):
    return [[F(0) for _ in range(n)] for _ in range(m)]


def norm2(a):
    return sum((x * x for row in a for x in row), F(0))


def solve(a, b):
    n = len(a)
    assert len(b) == n and all(len(row) == n for row in a)
    q = [list(a[i]) + [b[i]] for i in range(n)]
    for k in range(n):
        pivot = next(i for i in range(k, n) if q[i][k])
        q[k], q[pivot] = q[pivot], q[k]
        divisor = q[k][k]
        q[k] = [v / divisor for v in q[k]]
        for i in range(n):
            if i != k:
                factor = q[i][k]
                q[i] = [x - factor * y for x, y in zip(q[i], q[k])]
    return [row[-1] for row in q]


def encoded(a):
    return [[str(x) for x in row] for row in a]


def hidden_coordinate_solve():
    # y = G W phi, with every other block, feature, and target held fixed.
    g = [[F(2), F(1)], [F(0), F(1)]]
    phi = [[F(1), F(0), F(1)], [F(0), F(1), F(1)]]
    target = [[F(1), F(2), F(1)], [F(2), F(-1), F(0)]]
    prior = zeros(2, 2)
    lam = F(1, 4)
    a = matmul(trans(g), g)
    s = matmul(phi, trans(phi))
    c = add(matmul(matmul(trans(g), target), trans(phi)), scale(prior, lam))
    normal = [[a[i][j] * s[v][u] + (lam if i == j and u == v else 0)
               for j in range(2) for v in range(2)] for i in range(2) for u in range(2)]
    flat = solve(normal, [c[i][u] for i in range(2) for u in range(2)])
    w = [flat[:2], flat[2:]]
    gradient = add(add(matmul(matmul(a, w), s), scale(w, lam)), neg(c))
    assert gradient == zeros(2, 2)

    def objective(weight):
        error = add(matmul(matmul(g, weight), phi), neg(target))
        return (norm2(error) + lam * norm2(add(weight, neg(prior)))) / 2

    optimum = objective(w)
    assert optimum < objective(prior)
    # Check the exact quadratic identity, not just a numerical tolerance.
    checks = 0
    for values in itertools.product((F(-1, 2), F(0), F(1, 2)), repeat=4):
        delta = [list(values[:2]), list(values[2:])]
        difference = objective(add(w, delta)) - optimum
        expected = (norm2(matmul(matmul(g, delta), phi)) + lam * norm2(delta)) / 2
        assert difference == expected and difference >= 0
        checks += 1
    # Directly copying the final teacher target into an internal scalar head
    # can move a globally perfect circuit away from the correct output.
    old_weight = F(1, 2)
    naive_weight = F(1)
    old_loss = (2 * old_weight - 1) ** 2 / 2
    naive_loss = (2 * naive_weight - 1) ** 2 / 2
    assert old_loss == 0 and naive_loss == F(1, 2)
    return {"stationarity_exact": True, "perturbation_identity_checks": checks,
            "solution": encoded(w), "objective": str(optimum),
            "naive_internal_target_counterexample": {"old_loss": str(old_loss), "new_loss": str(naive_loss)},
            "scope": "fixed affine downstream operator G; no claim for changing or nonlinear downstream blocks"}


def preservation_boundaries():
    # Exact old keys, exact projector and exact arithmetic.
    old_key = [[F(1)], [F(0)]]
    projector = [[F(0), F(0)], [F(0), F(1)]]
    delta = [[F(0), F(1)]]
    assert matmul(projector, old_key) == zeros(2, 1)
    assert matmul(delta, old_key) == zeros(1, 1)
    drifted_key = [[F(1)], [F(1, 8)]]
    assert matmul(delta, drifted_key) == [[F(1, 8)]]
    # With full row-rank retained keys, a preserving update must be zero.
    full_keys = eye(2)
    assert matmul(delta, full_keys) == delta and norm2(delta) > 0

    q = 1 << 24
    ideal_delta = [F(2, 3 * q), F(-1, 3 * q)]
    feature = [F(1), F(2)]
    assert sum(x * y for x, y in zip(ideal_delta, feature)) == 0

    def rne(x):
        sign = -1 if x < 0 else 1
        x = abs(x)
        whole, remainder = divmod(x.numerator, x.denominator)
        if 2 * remainder > x.denominator or (2 * remainder == x.denominator and whole % 2):
            whole += 1
        return sign * whole

    weights_q24 = [rne(x * q) for x in ideal_delta]
    features_q24 = [q, 2 * q]
    # Same accumulator scaling and toward-zero final division as CellHeadV1;
    # this chosen positive accumulator is exactly divisible, with no overflow.
    accumulator = sum(x * y for x, y in zip(weights_q24, features_q24))
    score_q24 = accumulator // q
    assert weights_q24 == [1, 0] and score_q24 == 1
    assert all(abs(v) <= 8 * q for v in weights_q24 + features_q24)
    return {"fixed_keys_preserved_exactly": True, "key_drift_leak": "1/8",
            "full_row_rank_preservation_allows_only_zero_update": True,
            "q24_weight_rounding": {"weights_q24": weights_q24, "features_q24": features_q24,
                                    "ideal_change": "0", "actual_head_score_change_q24": score_q24},
            "scope": "finite frozen key matrix; no universal knowledge or post-feature-change guarantee"}


def projected_modulator_boundary():
    # Nine parameter groups, eight broadcast modulators, fixed eligibility=1.
    # Each group projection has L1 <= 1. All numbers below fit Q24 exactly.
    b = eye(8) + [[F(1, 8) for _ in range(8)]]
    null_direction = [F(-1, 8) for _ in range(8)] + [F(1)]
    assert matmul([null_direction], b) == zeros(1, 8)
    learning_rate = F(1, 4)
    old_loss = sum(x * x for x in null_direction) / 2
    checks = 0
    for signs in itertools.product((-1, 1), repeat=8):
        modulator = [[F(x, 16)] for x in signs]
        update = [r[0] * learning_rate for r in matmul(b, modulator)]
        assert sum(u * v for u, v in zip(update, null_direction)) == 0
        assert sum(abs(u) for u in update) < 1  # no global or group clipping
        new_loss = sum((u - v) ** 2 for u, v in zip(update, null_direction)) / 2
        assert new_loss - old_loss == sum(u * u for u in update) / 2 > 0
        checks += 1
    return {"groups": 9, "modulators": 8, "rank": 8, "exact_broadcast_cases": checks,
            "orthogonal_target": [str(v) for v in null_direction],
            "all_checked_nonzero_updates_increase_this_quadratic_loss": True,
            "scope": "fixed projections, fixed eligibility, unclipped update; changing traces/maps can change the subspace"}


def sparse_topk_boundary():
    q = 1 << 24
    # Actual sparse kernel's positive-score selection and lowest-index tie rule,
    # first tick, width5/top_k1, zero thresholds/inhibition and no temporal past.
    left = [q, q - 1, 0, 0, 0]
    right = [q - 1, q, 0, 0, 0]

    def top1(drive):
        positive = sorted(((i, v) for i, v in enumerate(drive) if v > 0), key=lambda pair: (-pair[1], pair[0]))
        out = [0] * 5
        if positive:
            i, v = positive[0]
            out[i] = min(v, 8 * q)
        return out

    a, b = top1(left), top1(right)
    input_distance = max(abs(x - y) for x, y in zip(left, right))
    output_distance = max(abs(x - y) for x, y in zip(a, b))
    assert input_distance == 1 and output_distance == q
    return {"width": 5, "top_k": 1, "input_linf_difference_q24": input_distance,
            "activation_linf_difference_q24": output_distance, "finite_difference_gain": q,
            "scope": "source-bound selection equations, not execution of the Rust sparse_tick API"}


def main():
    t0, cpu0 = time.perf_counter(), time.process_time()
    cases = {"hidden_coordinate_solve": hidden_coordinate_solve(),
             "preservation_boundaries": preservation_boundaries(),
             "projected_modulator_boundary": projected_modulator_boundary(),
             "sparse_topk_boundary": sparse_topk_boundary()}
    root = Path(__file__).resolve().parent
    result = {"schema": "circuit-credit-exact-arithmetic-checks-v1", "status": "PASS_ALL_STATED_LEMMAS",
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "audited_neuron_manifest_sha256": hashlib.sha256((root / "SOURCE_IDENTITIES_V3.json").read_bytes()).hexdigest(),
              "cases": cases, "wall_seconds": time.perf_counter() - t0,
              "process_cpu_seconds": time.process_time() - cpu0,
              "process_peak_rss_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "model_calls": 0, "gpu_work": 0, "native_rust_tests": 0,
              "limitations": ["No trained-model efficacy, speedup or reward result is established.",
                              "Exact arithmetic examples verify equations under their stated assumptions.",
                              "Source-bound Q24 examples are independent arithmetic controls, not native qualifications."]}
    raw = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode()
    with (root / "EXACT_ARITHMETIC_RESULTS_V1.json").open("xb") as output:
        output.write(raw)
    print(raw.decode(), end="")


if __name__ == "__main__":
    main()
