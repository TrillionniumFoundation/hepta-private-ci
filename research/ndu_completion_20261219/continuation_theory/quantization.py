"""Exact finite action quantization; no model execution or training."""

from fractions import Fraction


def normalize(weights, legal):
    """Normalize nonnegative rational weights over a sorted public legal menu."""
    weights = tuple(Fraction(x) for x in weights)
    legal = tuple(legal)
    if not legal or tuple(sorted(set(legal))) != legal:
        raise ValueError("legal menu must be nonempty, sorted and unique")
    if any(type(i) is not int or not 0 <= i < len(weights) for i in legal):
        raise ValueError("invalid legal action index")
    if any(w < 0 for w in weights):
        raise ValueError("negative probability weight")
    total = sum(weights[i] for i in legal)
    if not total:
        raise ValueError("legal menu has zero probability mass")
    return tuple(weights[i] / total if i in legal else Fraction(0)
                 for i in range(len(weights)))


def quantize(weights, legal, shares, scheme="direct"):
    """Use largest remainders, with an explicit optional reserve-one bias.

    Ties go to the lowest action index. The returned integer counts sum to
    shares, and illegal actions receive zero. Direct rounding preserves an
    input zero; reserve-one intentionally does not preserve zero support.
    """
    if type(shares) is not int or shares <= 0:
        raise ValueError("shares must be a positive integer")
    if scheme not in ("direct", "reserve-one"):
        raise ValueError("unknown quantizer scheme")
    p = normalize(weights, legal)
    reserve = 1 if scheme == "reserve-one" else 0
    available = shares - reserve * len(legal)
    if available < 0:
        raise ValueError("shares do not cover the required reservation")
    quota = tuple(available * x for x in p)
    counts = [x.numerator // x.denominator for x in quota]
    left = available - sum(counts)
    order = sorted(legal, key=lambda i: (-(quota[i] - counts[i]), i))
    for i in order[:left]:
        counts[i] += 1
    for i in legal:
        counts[i] += reserve
    return tuple(counts)


def total_variation(p, q):
    p, q = tuple(map(Fraction, p)), tuple(map(Fraction, q))
    if len(p) != len(q) or sum(p) != 1 or sum(q) != 1:
        raise ValueError("two probability vectors of equal length required")
    if any(x < 0 for x in p + q):
        raise ValueError("negative probability")
    return sum(abs(a - b) for a, b in zip(p, q)) / 2


def direct_tv_bound(action_count, shares):
    """Universal largest-remainder TV bound; analytic proof is in the note."""
    if type(action_count) is not int or action_count <= 0:
        raise ValueError("positive action count required")
    if type(shares) is not int or shares <= 0:
        raise ValueError("positive share count required")
    return min(Fraction(1), Fraction(action_count * action_count // 4,
                                     action_count * shares))


def reserved_tv_bound(p, legal, shares):
    p = normalize(p, legal)
    k = len(legal)
    if shares < k:
        raise ValueError("shares do not cover the required reservation")
    uniform = tuple(Fraction(1, k) if i in legal else Fraction(0)
                    for i in range(len(p)))
    bias = Fraction(k, shares) * total_variation(p, uniform)
    return min(Fraction(1), bias + direct_tv_bound(k, shares))


def trajectory_tv_bound(per_step_bounds):
    """Coupling bound for uniformly bounded conditional action/kernel errors."""
    same = Fraction(1)
    for bound in per_step_bounds:
        bound = Fraction(bound)
        if not 0 <= bound <= 1:
            raise ValueError("TV bound outside [0,1]")
        same *= 1 - bound
    return 1 - same
