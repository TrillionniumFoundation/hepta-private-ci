"""Finite new-caller fixtures. No cases are constructed at module import."""
import math
import struct
from fractions import Fraction

import numpy as np

from numeric import require

VECTOR_GROUPS = dict(anchors=4, onehot=10, midpoints=24, magnitudes=20, remaining=8, invalid=14)
VECTOR_STATUSES = {0: 62, 12: 4, 13: 4, 14: 3, 15: 3, 16: 4}
ABI_CASES = (("source_oversize", 1 << 32), ("source_null", 2 << 32),
             ("output_null", 2 << 32), ("overlap", 4 << 32), ("short_source", 10), ("short_output", 11))


def vectors(scale):
    def make(name, group, changes, expected):
        x = np.zeros(96, dtype="<f8")
        x[16], x[92] = 1.0, 0.5
        for index, value in changes.items():
            x[index] = value
        return dict(name=name, group=group, x=x, expected_status=expected)
    for name, changes in (("root", {}), ("negative_zero", {0: -0.0, 26: -0.0, 90: -0.0, 92: -0.0, 93: -0.0}),
                           ("used_T", {90: 1.0}), ("used_I", {91: 1.0})):
        yield make(name, "anchors", changes, 0)
    for position in range(10):
        changes = {i: float(i == 16 + position) for i in range(16, 26)}
        yield make(f"onehot_{position}", "onehot", changes, 0)
    for sign in (-1, 1):
        for k in range(4):
            center = sign * (k + 0.5) / (1 << scale)
            for side, value in enumerate((np.nextafter(center, -np.inf), center, np.nextafter(center, np.inf))):
                yield make(f"midpoint_{sign}_{k}_{side}", "midpoints", {0: value}, 0)
    tiny, normal = float.fromhex("0x0.0000000000001p-1022"), float.fromhex("0x1p-1022")
    values = (0.0, -0.0, tiny, -tiny, normal, -normal, 1.0, -1.0, np.nextafter(1.0, 0), np.nextafter(-1.0, 0))
    for coordinate in (0, 92):
        for index, value in enumerate(values):
            yield make(f"magnitude_{coordinate}_{index}", "magnitudes", {coordinate: value}, 0)
    remaining = (-1024.0, 1024.0, np.nextafter(-1024.0, 0), np.nextafter(1024.0, 0),
                 np.nextafter(-1024.0, -np.inf), np.nextafter(1024.0, np.inf),
                 np.finfo(np.float64).max, -np.finfo(np.float64).max)
    for index, value in enumerate(remaining):
        yield make(f"remaining_{index}", "remaining", {92: value}, 0 if index < 4 else 16)
    invalid = (
        ("nan", {0: float("nan")}, 12), ("positive_inf", {92: float("inf")}, 12),
        ("negative_inf", {95: -float("inf")}, 12),
        ("hidden_range", {0: np.nextafter(1.0, np.inf)}, 13), ("negative_image", {26: -tiny}, 13),
        ("confidence_range", {94: np.nextafter(1.0, np.inf)}, 13),
        ("fractional_used", {90: .5}, 14), ("both_used", {90: 1.0, 91: 1.0}, 14),
        ("no_token", {16: 0.0}, 15), ("two_tokens", {17: 1.0}, 15),
        ("priority_finite", {95: float("nan"), 0: 2.0, 90: .5, 16: 0.0, 92: 1025.0}, 12),
        ("priority_continuous", {0: 2.0, 90: .5, 16: 0.0, 92: 1025.0}, 13),
        ("priority_used", {90: .5, 16: 0.0, 92: 1025.0}, 14),
        ("priority_onehot", {16: 0.0, 92: 1025.0}, 15))
    for name, changes, status in invalid:
        yield make(name, "invalid", changes, status)


def exact_reference(raw, profile):
    """Scalar finite checks plus independent exact dyadic floor/parity rounding."""
    x = struct.unpack("<96d", raw)
    if any(not math.isfinite(v) for v in x):
        return 12, None, None
    if any(not (-1 if i < 16 else 0) <= v <= 1 for i, v in enumerate(x) if i != 92):
        return 13, None, None
    if any(x[i] not in (0.0, 1.0) for i in (90, 91)) or x[90] + x[91] > 1:
        return 14, None, None
    if any(v not in (0.0, 1.0) for v in x[16:26]) or sum(x[16:26]) != 1:
        return 15, None, None
    if abs(x[92]) > 1024:
        return 16, None, None
    integers = []
    for value in x:
        z = Fraction.from_float(value) * (1 << profile.scale)
        floor, remainder = divmod(z.numerator, z.denominator)
        integers.append(floor + int(2 * remainder > z.denominator or
                                    (2 * remainder == z.denominator and floor % 2)))
    require(all(abs(v) <= bound for v, bound in zip(integers, profile.data["input_abs_limits"])), "Exact input box")
    scores = list(profile.data["integer_bias"])
    for i, value in enumerate(integers):
        for j in range(3):
            product = value * profile.data["integer_weight"][i][j]
            require(-(1 << 63) <= product < (1 << 63), "Exact product bound")
            scores[j] += product
            require(abs(scores[j]) <= profile.bounds[j], "Exact prefix bound")
    return 0, tuple(scores), tuple(integers)


def action_fixtures(profile):
    errors = [Fraction(int(n), int(d)) for n, d in profile.data["real_logit_error"]]
    denominator = profile.data["score_denominator"]
    for action, other in ((0, 1), (1, 0), (0, 2), (2, 0)):
        threshold = profile.thresholds[action][other]
        exact_bound = denominator * (errors[action] + errors[other])
        require(threshold == exact_bound.numerator // exact_bound.denominator + 1, "Stored strict integer threshold")
        legal = [i in (action, other) for i in range(3)]
        for offset in (-1, 0, 1):
            gap = threshold + offset
            scores = [0, 0, 0]
            scores[action] = gap
            require(gap <= profile.bounds[action], "Predeclared threshold fixture fits this profile")
            selected = max((i for i in range(3) if legal[i]), key=lambda i: (scores[i], -i))
            yield dict(name=f"strict_{action}_{other}_{offset}", scores=scores, legal=legal,
                expected_action=selected, expected_strict=gap > exact_bound)
    yield dict(name="all_tie", scores=[0, 0, 0], legal=[True, True, True], expected_action=0, expected_strict=False)
    yield dict(name="only_stop", scores=[0, 0, 0], legal=[True, False, False], expected_action=0, expected_strict=True)


def menu_fixtures():
    states = (((False, False), 5792), ((True, False), 9280), ((True, False), 9568),
              ((False, True), 11008), ((False, True), 11296))
    budgets = (6080, 6367, 6368, 9568, 9856, 11296, 11584, 14496, 15072, 18000)
    for used, spent in states:
        for reserve in (288, 576):
            for budget in budgets:
                expected = None if spent + reserve > budget else [
                    True,
                    not used[0] and budget - spent >= reserve + 3200 + (0 if used[1] else reserve),
                    not used[1] and budget - spent >= reserve + 4928 + (0 if used[0] else reserve)]
                yield dict(used=used, spent=spent, reserve=reserve, budget=budget, expected=expected)
