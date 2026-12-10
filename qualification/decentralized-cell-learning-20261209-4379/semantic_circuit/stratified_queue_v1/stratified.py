"""Exact small strata. All counts and gains here are integers, not floats."""

from itertools import product
from math import comb, prod


def region(population, sizes, observed, weights, numerator, denominator):
    """Return possible residual failure counts, excluding the probes themselves."""
    if not population or not 0 < numerator < denominator:
        raise ValueError("empty population vector or invalid risk budget")
    groups = tuple(zip(population, sizes, observed, weights, strict=True))
    if any(not (0 <= k <= s <= m and q >= 0) for m, s, k, q in groups):
        raise ValueError("invalid count, sampling plan or evidence ordering")
    if any(type(v) != int for v in (*population, *sizes, *observed, *weights, numerator, denominator)):
        raise TypeError("integer quantities required")
    threshold = sum(k * q for _, _, k, q in groups)
    draws = prod(comb(m, s) for m, s, _, _ in groups)
    keep = []
    for residual in product(*(range(m - s + 1) for m, s, _, _ in groups)):
        weights_by_score = {0: 1}
        for (m, s, k, q), z in zip(groups, residual, strict=True):
            total = k + z
            after = {}
            for x in range(max(0, s - m + total), min(s, total) + 1):
                multiplicity = comb(total, x) * comb(m - total, s - x)
                for score, count in weights_by_score.items():
                    new = score + q * x
                    if new <= threshold:
                        after[new] = after.get(new, 0) + count * multiplicity
            weights_by_score = after
        if denominator * sum(weights_by_score.values()) > numerator * draws:
            keep.append(residual)
    if not keep:
        raise AssertionError("the zero-residual vector must always be retained")
    return tuple(keep)


def lower(possible, selected_by_layer, cost):
    """Items are (success floor, failure penalty); losses nonnegative.

    Unselected unaudited members have zero coefficients. Callers bind each
    selected row to a distinct committed, unaudited cluster in its stratum.
    """
    if type(cost) != int or cost < 0:
        raise ValueError("audit and other fixed charges must be nonnegative integer ticks")
    prefixes = []
    success = -cost
    for rows in selected_by_layer:
        penalties = []
        for b, d in rows:
            if type(b) != int or type(d) != int or d < 0:
                raise ValueError("invalid gain envelope")
            success += b
            penalties.append(d)
        sums = [0]
        for d in sorted(penalties, reverse=True):
            sums.append(sums[-1] + d)
        prefixes.append(sums)
    worst = max(sum(v[min(z, len(v) - 1)] for z, v in zip(layout, prefixes, strict=True))
                for layout in possible)
    return success - worst
