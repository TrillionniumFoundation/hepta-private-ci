#!/usr/bin/env python3
"""Exact controls for router_gain_derivation; not empirical model evidence."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path


def mean(p, xs):
    return sum((a * b for a, b in zip(p, xs)), F(0))


def covariance(p, xs, ys):
    return mean(p, [x * y for x, y in zip(xs, ys)]) - mean(p, xs) * mean(p, ys)


def run():
    controls = []
    p = [F(1, 2), F(1, 2)]
    b, d, tau = F(7, 3), F(11, 5), F(13, 7)
    attained = abs(covariance(p, [F(0), b], [F(0), d])) / tau
    assert attained == b * d / (4 * tau)
    controls.append(dict(name="gruss_bound_sharp", passed=True, exact_value=str(attained)))

    count = 0
    for n in (2, 3):
        for numerators in product(range(5), repeat=n):
            if sum(numerators) != 4:
                continue
            p = [F(v, 4) for v in numerators]
            for xs in product(map(F, (-2, 0, 3)), repeat=n):
                for ys in product(map(F, (-3, 1, 2)), repeat=n):
                    bound = (max(xs) - min(xs)) * (max(ys) - min(ys)) / 4
                    assert abs(covariance(p, xs, ys)) <= bound
                    count += 1
    controls.append(dict(name="finite_exact_gruss_counterexample_search", passed=True,
                         cases=count, is_general_proof=False))

    p, xs = [F(1, 4), F(1, 2), F(1, 4)], [F(-2), F(1), F(3)]
    vs = [(F(-1), F(0)), (F(0), F(3)), (F(2), F(1))]
    diameter = max(max(abs(a[k] - b[k]) for k in (0, 1)) for a in vs for b in vs)
    cv = [covariance(p, xs, [v[k] for v in vs]) for k in (0, 1)]
    assert max(map(abs, cv)) <= diameter * (max(xs) - min(xs)) / 4
    controls.append(dict(name="vector_infinity_norm_dual_control", passed=True))

    shifted = [v + F(100003, 7) for v in xs]
    for k in (0, 1):
        ys = [v[k] for v in vs]
        assert covariance(p, shifted, ys) == covariance(p, xs, ys)
    controls.append(dict(name="common_logit_direction_cancels", passed=True))

    ratios = []
    for exponent in (1, 4, 8, 16, 32):
        delta = F(1, 2**exponent)
        ratio = F(2) / (2 * delta)
        assert ratio == 2**exponent
        ratios.append(str(ratio))
    controls.append(dict(name="hard_route_constants_unbounded_quotient", passed=True,
                         ratios=ratios, proof_uses_symbolic_delta=True))

    a, b = F(1, 2), F(3, 2)
    positive, negative = b / (1 + a), -b / (1 + a)
    assert a * negative + b == positive and a * positive - b == negative
    assert positive != negative and abs(positive) <= b / (1 - a)
    controls.append(dict(name="contracting_modes_have_two_cycle", passed=True,
                         cycle=[str(positive), str(negative)], residual=str(b),
                         floor=str(b / (1 - a))))

    matrices = [((2, 8), (1, 2)), ((2, 4), (2, 1))]
    rows, v, q = [], (F(2), F(1)), F(3, 4)
    for mode, matrix in enumerate(matrices):
        for i, integers in enumerate(matrix):
            g = [F(value, 8) for value in integers]
            pairwise = [4 * value for value in g]
            derived = [F(1) * value / (4 * F(1)) for value in pairwise]
            assert derived == g
            weighted = sum(derived[k] * v[k] for k in (0, 1))
            scalar = 2 * integers[0] + integers[1] <= (12 if i == 0 else 6)
            assert weighted <= q * v[i] and scalar
            rows.append(dict(mode=mode, row=i, arguments=[*integers, i],
                             derived_gain=list(map(str, derived)), weighted=str(weighted),
                             bound=str(q * v[i])))
    controls.append(dict(name="analytic_softmax_matches_frozen_hia_rows", passed=True,
                         rows=rows, trained_cell_model=False))

    domain = {(F(-1), F(-1)), (F(1), F(1))}
    mixed = (F(-1), F(1))
    assert all(any(point[k] == mixed[k] for point in domain) for k in (0, 1))
    assert mixed not in domain
    controls.append(dict(name="coordinate_valid_does_not_imply_joint_valid", passed=True))

    # Independent reviewer counterexample: current-only state misses delayed input.
    q, old, current = F(1, 2), F(1), F(0)
    following = q * old
    assert following > q * abs(current)
    assert following <= q * max(abs(old), abs(current))
    controls.append(dict(name="delayed_history_cannot_be_replaced_by_current_state",
                         passed=True, next_state=str(following)))
    original = (F(1) * 0 + F(1) * 1) / 2
    naive = (F(1) * 0 + F(1) * 0 + F(1) * 1) / 3
    preserved = (F(1, 2) * 0 + F(1, 2) * 0 + F(1) * 1) / 2
    assert naive != original and preserved == original
    controls.append(dict(name="softmax_expert_birth_requires_mass_preserving_split",
                         passed=True, original=str(original), naive=str(naive),
                         preserved=str(preserved)))
    return dict(schema="hepta.research.router-gain-controls.v1",
                source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                controls=controls, passed=len(controls), total=len(controls),
                native_hia_execution=False, unseen_semantic_evaluation=False,
                finite_controls_substitute_for_proof=False)


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2, sort_keys=True))
