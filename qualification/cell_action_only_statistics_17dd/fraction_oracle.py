"""Exact diagonal-ridge oracle, independent of the Rust residual implementation.

Real affine SUM loss only. No Q24 inference, empirical generalization, teacher
truth or reward claim follows from these arithmetic equalities.
"""
import json
from fractions import Fraction as F

Q = 1 << 24
Z = [[F(-1), F(0), F(1)], [F(1), F(0), F(1)]]
Y = [[F(1), F(0)], [F(0), F(1)]]
P = [[F(0)] * 3, [F(0)] * 3]
W = [[-F(1, 4), F(0), F(1, 4)], [F(1, 4), F(0), F(1, 4)]]
LAMBDA = F(2)
H_DIAGONAL = [F(4), F(2), F(4)]


def objective(weights, prior, targets):
    loss = sum(
        (sum(w * x for w, x in zip(row, z)) - y[o]) ** 2
        for z, y in zip(Z, targets)
        for o, row in enumerate(weights)
    )
    penalty = LAMBDA * sum(
        (w - p) ** 2 for row, old in zip(weights, prior) for w, p in zip(row, old)
    )
    return loss + penalty


def gap_and_bound(candidate, optimum):
    delta = [[w - optimum[o][j] for j, w in enumerate(row)] for o, row in enumerate(candidate)]
    gap = sum(d * d * h for row in delta for d, h in zip(row, H_DIAGONAL))
    bound = sum((d * h) ** 2 for row in delta for d, h in zip(row, H_DIAGONAL)) / LAMBDA
    return gap, bound


def binary(value):
    numerator, denominator = value.numerator, value.denominator
    assert denominator & (denominator - 1) == 0
    if numerator == 0:
        return [0, 0]
    exponent = -(denominator.bit_length() - 1)
    while numerator % 2 == 0:
        numerator //= 2
        exponent += 1
    return [numerator, exponent]


assert objective(W, P, Y) == 1
assert gap_and_bound(W, W) == (F(0), F(0))
tick = [row.copy() for row in W]
tick[0][0] += F(1, Q)
tick_gap, tick_bound = gap_and_bound(tick, W)
assert objective(tick, P, Y) - objective(W, P, Y) == tick_gap == F(1, 1 << 46)
assert tick_bound == F(1, 1 << 45)

# Explicit synthetic full-channel oracle; never synthesize this supervision from
# an observed teacher action. Its labels are specified independently here.
parent_value = [F(Q // 3, Q), F(0), F(Q // 7, Q)]
full_prior = P + [parent_value]
full_candidate = W + [parent_value]
full_targets = [y + [sum(w * x for w, x in zip(parent_value, z))] for y, z in zip(Y, Z)]
assert objective(full_candidate, full_prior, full_targets) == 1
changed_targets = [y[:-1] + [y[-1] + z[0]] for y, z in zip(full_targets, Z)]
full_optimum = [row.copy() for row in full_candidate]
full_optimum[2][0] += F(1, 2)
full_gap, full_bound = gap_and_bound(full_candidate, full_optimum)
assert objective(full_candidate, full_prior, changed_targets) - objective(full_optimum, full_prior, changed_targets) == full_gap == 1
assert full_bound == 2

print(json.dumps({
    "scope": "exact real affine SUM-ridge, fixed parent, lambda=2",
    "action_outputs": 2,
    "full_outputs": 3,
    "features_including_bias": 3,
    "action_optimum_q24": [[-Q // 4, 0, Q // 4], [Q // 4, 0, Q // 4]],
    "action_exact_gap": "0",
    "action_certificate_binary": [0, 0],
    "one_action_tick_true_gap": str(tick_gap),
    "one_action_tick_bound": str(tick_bound),
    "one_action_tick_certificate_binary": binary(tick_bound),
    "same_artifact_changed_full_target_true_gap": str(full_gap),
    "same_artifact_changed_full_target_bound": str(full_bound),
    "same_artifact_changed_full_target_certificate_binary": binary(full_bound),
    "action_residual_products": 30,
    "action_bound_squares": 6,
    "full_residual_products": 45,
    "full_bound_squares": 9,
}, indent=2))
