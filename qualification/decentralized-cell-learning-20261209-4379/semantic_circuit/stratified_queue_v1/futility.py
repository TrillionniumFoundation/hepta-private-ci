"""Reject-only finite-population arithmetic, with no access to fresh labels."""
from fractions import Fraction
from itertools import product
import json
from math import comb, prod


def zero_tail(population, samples, weights, residual):
    """P(sum q X=0) at K=residual under independent stratum draws."""
    rows = tuple(zip(population, samples, weights, residual, strict=True))
    if not all(0 <= s <= m and 0 <= z <= m - s and q >= 0
               and all(type(x) == int for x in (m, s, q, z)) for m, s, q, z in rows):
        raise ValueError('invalid count or weight')
    return prod((Fraction(comb(m - z, s), comb(m, s))
                 for m, s, q, z in rows if q > 0), start=Fraction(1))


def support(rows, z):
    """Maximum gross gain of any subset at one surviving residual count."""
    if not 0 <= z <= len(rows) or any(d < 0 for _, d in rows):
        raise ValueError('unsupported residual count or loss')
    return max(sum(max(0, b - max(0, d - t)) for b, d in rows) - z * t
               for t in {0} | {d for _, d in rows})


def threshold_check():
    rows = [(8, 1), (3, 10), (6, 8), (-1, 0)]
    answers = []
    for z in range(5):
        candidates = []
        for bits in product([0, 1], repeat=4):
            kept = [row for row, take in zip(rows, bits, strict=True) if take]
            candidates.append(sum(b for b, d in kept) -
                              sum(sorted((d for b, d in kept), reverse=True)[:z]))
        value = support(rows, z)
        assert value == max(candidates)
        answers.append(value)
    return answers


def adverse():
    total, sizes, point = (5, 4), (2, 2), (2, 1)
    tail = zero_tail(total, sizes, (2, 1), point)
    assert tail == Fraction(3, 20) > Fraction(1, 20)
    ratios = [Fraction(z, n - s) for z, n, s in zip(point, total, sizes, strict=True)]
    assert min(ratios) > Fraction(7, 16)
    pilot, probes = 2, 2 * sum(sizes)
    return {'zero_tail': str(tail), 'loss_fractions': list(map(str, ratios)),
            'best_full_audit_floor_including_empty': -pilot - probes,
            'avoided_ticks_if_cancelable': probes, 'remaining_sunk_ticks': pilot}


def mix():
    keep = [z for z in product(range(2), repeat=2)
            if zero_tail((2, 2), (1, 1), (1, 1), z) > Fraction(1, 4)]
    assert keep == [(0, 0), (0, 1), (1, 0)]
    pure = min(sum(support([(7, 16)], z) for z in point) - 4 for point in keep)
    mean = [Fraction(a + b, 2) for a, b in zip(keep[1], keep[2], strict=True)]
    mixture = sum(max(0, 7 - 16 * p) for p in mean) - 4
    exact = max(min(sum(x * (7 - 16 * z) for x, z in zip(bits, point, strict=True))
                    - 4 for point in keep) for bits in product(range(2), repeat=2))
    assert pure == 3 and mixture == exact == -4
    return {'single_point_upper': pure, 'mixture_upper': int(mixture),
            'max_subset_worst_case': exact}


if __name__ == '__main__':
    assert zero_tail((48,), (6,), (1,), (17,)) > Fraction(1, 20)
    assert zero_tail((48,), (6,), (1,), (18,)) <= Fraction(1, 20)
    keep_auditing = support([(7, 16)] * 42, 17) - 12
    assert keep_auditing == 10
    print(json.dumps({'schema': 'hepta.stratified_futility_controls.v1',
                      'support_by_z': threshold_check(), 'nine': adverse(), 'mixed': mix(),
                      'must_check_labels_before_any_release': keep_auditing,
                      'new_labels': 0, 'new_model_calls': 0, 'new_random_draws': 0}))
