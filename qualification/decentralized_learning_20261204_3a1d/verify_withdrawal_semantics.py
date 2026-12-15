"""Exact rational checks for fixed-parent source subtraction versus unlearning.

This verifies mathematical statements, not Rust compilation or adoption gates.
It uses only Python's standard library; no model, network, or long run is needed.
"""

from fractions import Fraction as F
from itertools import product
import json
import time

Q = 1 << 24


def solve(a, b):
    """Gauss-Jordan over Fractions, for small exact positive definite examples."""
    n = len(b)
    rows = [[F(v) for v in row] + [F(y)] for row, y in zip(a, b)]
    for j in range(n):
        pivot = next(i for i in range(j, n) if rows[i][j])
        rows[j], rows[pivot] = rows[pivot], rows[j]
        scale = rows[j][j]
        rows[j] = [v / scale for v in rows[j]]
        for i in range(n):
            if i != j:
                ratio = rows[i][j]
                rows[i] = [v - ratio * u for v, u in zip(rows[i], rows[j])]
    return [row[-1] for row in rows]


def moments(samples, p, k):
    g = [[F(0) for _ in range(p)] for _ in range(p)]
    h = [[F(0) for _ in range(p)] for _ in range(k)]
    for z, y in samples:
        for i, j in product(range(p), repeat=2):
            g[i][j] += F(z[i]) * F(z[j])
        for r, j in product(range(k), range(p)):
            h[r][j] += F(y[r]) * F(z[j])
    return g, h


def fit(g, h, prior, ridge=F(1)):
    p = len(g)
    a = [[g[i][j] + (ridge if i == j else 0) for j in range(p)] for i in range(p)]
    return [solve(a, [h[r][j] + ridge * prior[r][j] for j in range(p)]) for r in range(len(h))]


def subtract(a, b):
    return [[x - y for x, y in zip(arow, brow)] for arow, brow in zip(a, b)]


def q24(value):
    value *= Q
    sign = -1 if value < 0 else 1
    value = abs(value)
    whole, remainder = divmod(value.numerator, value.denominator)
    return sign * (whole + (2 * remainder >= value.denominator))


def strings(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, list):
        return [strings(item) for item in value]
    if isinstance(value, dict):
        return {key: strings(item) for key, item in value.items()}
    return value


def main():
    start = time.perf_counter()
    # p=2: one non-bias feature followed by the appended bias; k=2 actions.
    # These are genuine one-hot action targets with zero non-bias features.
    clean_parent = [[F(0), F(0)], [F(0), F(0)]]
    source_a = [([0, 1], [1, 0])]
    source_b = [([0, 1], [0, 1])]
    ga, ha = moments(source_a, 2, 2)
    gb, hb = moments(source_b, 2, 2)
    contaminated_parent = fit(ga, ha, clean_parent)
    g_ab, h_ab = moments(source_a + source_b, 2, 2)
    g_after, h_after = subtract(g_ab, ga), subtract(h_ab, ha)
    assert g_after == gb and h_after == hb
    after_subtraction = fit(g_after, h_after, contaminated_parent)
    clean_retrain = fit(gb, hb, clean_parent)
    assert contaminated_parent == [[0, F(1, 2)], [0, 0]]
    assert after_subtraction == [[0, F(1, 4)], [0, F(1, 2)]]
    assert clean_retrain == [[0, 0], [0, F(1, 2)]]
    after_q = [[q24(v) for v in row] for row in after_subtraction]
    clean_q = [[q24(v) for v in row] for row in clean_retrain]
    assert after_q == [[0, 4194304], [0, 8388608]]
    assert clean_q == [[0, 0], [0, 8388608]]
    # Both choose action B at every input; equality of accuracy does not detect it.
    assert max(range(2), key=lambda r: after_subtraction[r][1]) == 1
    assert max(range(2), key=lambda r: clean_retrain[r][1]) == 1

    # Exact matrix identity for many positive-definite ridged retained objectives.
    checked = 0
    for x1, x2, y1, y2, ridge, p0, ps in product(
        (-1, 0, 1), (-1, 0, 1), (0, 1), (0, 1),
        (F(1, 2), F(1), F(2)), (F(0), F(1, 2)), (F(-1, 2), F(1)),
    ):
        g, h = moments([([x1, 1], [y1]), ([x2, 1], [y2])], 2, 1)
        clean_p = [[p0, F(0)]]
        dirty_p = [[ps, F(1, 2)]]
        observed = subtract(fit(g, h, dirty_p, ridge), fit(g, h, clean_p, ridge))
        a = [[g[i][j] + (ridge if i == j else 0) for j in range(2)] for i in range(2)]
        expected = [solve(a, [ridge * (dirty_p[0][j] - clean_p[0][j]) for j in range(2)])]
        assert observed == expected
        checked += 1

    # Retained data never observe a feature direction; the parent influence survives intact.
    nullspace_parent = [[F(3, 4), F(0)], [F(0), F(0)]]
    nullspace_after = fit(gb, hb, nullspace_parent)
    assert nullspace_after[0][0] == F(3, 4)

    # With no remaining rows, a prior-centered ridge objective returns the prior.
    zero_g, zero_h = moments([], 2, 2)
    empty_objective = fit(zero_g, zero_h, contaminated_parent)
    assert empty_objective == contaminated_parent
    assert empty_objective != clean_parent

    # Source-dependent hyperparameters retain influence despite a clean parent.
    fixed_g, fixed_h = moments([([1], [1])], 1, 1)
    hyperparameter_dirty = fit(fixed_g, fixed_h, [[F(0)]], F(1))
    hyperparameter_clean = fit(fixed_g, fixed_h, [[F(0)]], F(2))
    assert hyperparameter_dirty == [[F(1, 2)]]
    assert hyperparameter_clean == [[F(1, 3)]]

    # Source-dependent representations change the retained rows' moments as well.
    dirty_g, dirty_h = moments([([2], [1])], 1, 1)
    representation_dirty = fit(dirty_g, dirty_h, [[F(0)]])[0][0] * 2
    representation_clean = fit(fixed_g, fixed_h, [[F(0)]])[0][0]
    assert representation_dirty == F(4, 5) and representation_clean == F(1, 2)

    # Quantization may conceal a real coefficient difference; it does not prove source absence.
    quantized_dirty = F(1, 5 * Q)
    assert quantized_dirty != 0 and q24(quantized_dirty) == q24(F(0))

    # Actual native freeze uses nearest integer with ties away from zero.
    # Its repeated quantization cannot be collapsed into an unrounded affine map.
    one_quantum = F(1, Q)
    once = F(q24(one_quantum / 2), Q)
    twice = F(q24(once / 2), Q)
    collapsed = F(q24(one_quantum / 4), Q)
    assert once == twice == one_quantum and collapsed == 0
    trajectory = [one_quantum]
    for _ in range(32):
        trajectory.append(F(q24(trajectory[-1] / 2), Q))
    assert len(set(trajectory)) == 1

    result = {
        "scope": "exact mathematical proof checks; not native Rust execution, authorization, adoption, or privacy certification",
        "matrix_identity_cases": checked,
        "one_hot_counterexample": {
            "clean_parent": clean_parent,
            "source_influenced_parent": contaminated_parent,
            "after_exact_current_source_subtraction": after_subtraction,
            "clean_retraining_reference": clean_retrain,
            "after_subtraction_q24": after_q,
            "clean_reference_q24": clean_q,
            "both_choose_same_action": True,
        },
        "nullspace_retained_source_coefficient": nullspace_after[0][0],
        "empty_data_returns_contaminated_prior": empty_objective,
        "source_dependent_ridge": {"dirty": hyperparameter_dirty, "clean": hyperparameter_clean},
        "source_dependent_encoder_predictions": {"dirty": representation_dirty, "clean": representation_clean},
        "nonzero_real_gap_hidden_by_q24": quantized_dirty,
        "per_stage_quantization": {
            "source_influenced_parent_q24": 1,
            "one_round_q24": q24(once),
            "two_rounds_q24": q24(twice),
            "collapsed_two_round_map_q24": q24(collapsed),
            "constant_after_32_rounds": len(set(trajectory)) == 1,
        },
        "elapsed_seconds": time.perf_counter() - start,
    }
    print(json.dumps(strings(result), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
