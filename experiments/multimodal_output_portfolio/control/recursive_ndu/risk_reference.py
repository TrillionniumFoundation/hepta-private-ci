"""Finite conditional entropic utility and offline validation gates.

The caller supplies the probability model, conditioning event, population
support and frozen policy. Double-precision outputs are numerical evidence,
not directed-rounding interval certificates. See THEORY_ZH.md.
"""
from dataclasses import dataclass
import math
from typing import Sequence


@dataclass(frozen=True)
class Interval:
    estimate: float
    lower: float
    upper: float
    sample_count: int
    family_size: int
    family_error: float


def support(values: Sequence[float], probabilities: Sequence[float] | None):
    xs = tuple(float(x) for x in values)
    if not xs or not all(math.isfinite(x) for x in xs):
        raise ValueError("values must be a nonempty finite sequence")
    ps = ((1.0 / len(xs),) * len(xs) if probabilities is None
          else tuple(float(p) for p in probabilities))
    if len(ps) != len(xs) or any(not math.isfinite(p) or p < 0 for p in ps):
        raise ValueError("probabilities must be finite, nonnegative and aligned")
    total = math.fsum(ps)
    if not math.isclose(total, 1.0, rel_tol=0.0, abs_tol=1e-12):
        raise ValueError("probabilities must sum to one, not arbitrary weights")
    return tuple((x, p / total) for x, p in zip(xs, ps) if p > 0)


def ce(values: Sequence[float], eta: float,
       probabilities: Sequence[float] | None = None) -> float:
    """-log(E exp(-eta X))/eta; eta=0 is the exact mean branch.

    Small eta uses expm1/log1p without a truncated cumulant expansion.
    Large eta uses a shifted log sum; zero-mass outcomes are excluded.
    """
    if not math.isfinite(eta) or eta < 0:
        raise ValueError("eta must be finite and nonnegative")
    pairs = support(values, probabilities)
    lo, hi = min(x for x, _ in pairs), max(x for x, _ in pairs)
    if not math.isfinite(hi - lo):
        raise ValueError("the represented value range must be finite")
    mean = math.fsum(p * x for x, p in pairs)
    if eta == 0 or lo == hi or eta * (hi - lo) == 0:
        return mean
    if eta * (hi - lo) < 0.5:
        delta = math.fsum(p * math.expm1(-eta * (x - lo)) for x, p in pairs)
        answer = lo - math.log1p(delta) / eta
    else:
        terms = tuple(math.log(p) - eta * (x - lo) for x, p in pairs)
        top = max(terms)
        moment = top + math.log(math.fsum(math.exp(v - top) for v in terms))
        answer = lo - moment / eta
    return min(hi, max(lo, answer))


def ce_value_gradient(values: Sequence[float], eta: float,
                      probabilities: Sequence[float] | None = None):
    """Derivative w.r.t. each value, holding eta and probabilities fixed."""
    ce(values, eta, probabilities)
    xs = tuple(float(x) for x in values)
    ps = ((1.0 / len(xs),) * len(xs) if probabilities is None
          else tuple(float(p) for p in probabilities))
    lo = min(x for x, p in zip(xs, ps) if p > 0)
    logs = tuple(math.log(p) - eta * (x - lo) if p > 0 else -math.inf
                 for x, p in zip(xs, ps))
    top = max(logs)
    weights = tuple(math.exp(v - top) for v in logs)
    total = math.fsum(weights)
    return tuple(w / total for w in weights)


def iid_ce_interval(samples: Sequence[float], eta: float, *, lower: float,
                    upper: float, family_error: float, family_size: int = 1):
    """Two-sided Hoeffding interval for a declared finite simultaneous family.

    Bounds are known population bounds, never observed extrema. Samples must
    be iid conditional on frozen training and one conditioning node. Optional
    stopping, unbudgeted repeated gates and in-sample fitted labels invalidate
    this contract. Reused paired samples across candidates are permitted.
    """
    estimate = ce(samples, eta)
    if not (math.isfinite(lower) and math.isfinite(upper) and lower <= upper):
        raise ValueError("finite ordered population bounds are required")
    if any(x < lower or x > upper for x in samples):
        raise ValueError("sample outside declared population support")
    if not 0 < family_error < 1 or type(family_size) is not int or family_size < 1:
        raise ValueError("invalid simultaneous confidence contract")
    n, span = len(samples), upper - lower
    if not math.isfinite(span):
        raise ValueError("the represented population range must be finite")
    radius = math.sqrt(math.log(2 * family_size / family_error) / (2 * n))
    if span == 0:
        a = b = lower
    elif eta == 0:
        a = max(lower, estimate - span * radius)
        b = min(upper, estimate + span * radius)
    else:
        # T=1-exp(-eta*(X-lower)); CE=lower-log1p(-E[T])/eta.
        width = -math.expm1(-eta * span)
        mean_t = math.fsum(-math.expm1(-eta * (x - lower)) for x in samples) / n
        if width == 0:
            a, b = lower, upper
        else:
            t_lo = max(0.0, mean_t - width * radius)
            t_hi = min(width, mean_t + width * radius)
            a = upper if t_lo >= 1 else lower - math.log1p(-t_lo) / eta
            b = upper if t_hi >= 1 else lower - math.log1p(-t_hi) / eta
            a = max(lower, min(upper, a))
            b = min(upper, max(lower, b))
    return Interval(estimate, a, b, n, family_size, family_error)


def offline_policy_gate(baseline: str, intervals: dict[str, Interval], *, margin: float = 0.0):
    """Promote an entire frozen policy offline, otherwise retain the baseline.

    This is not a free online query/skip gate. Values include all declared
    deployment overhead. The intervals must belong to one simultaneously valid
    family; this function cannot verify independence or unseen support bounds.
    """
    if baseline not in intervals or not math.isfinite(margin) or margin < 0:
        raise ValueError("invalid baseline or margin")
    base = intervals[baseline]
    for interval in intervals.values():
        if (not all(math.isfinite(v) for v in (interval.lower, interval.estimate, interval.upper))
                or not interval.lower <= interval.estimate <= interval.upper
                or type(interval.sample_count) is not int or interval.sample_count < 1
                or type(interval.family_size) is not int or interval.family_size < 1
                or not 0 < interval.family_error < 1):
            raise ValueError("invalid numerical confidence interval")
        if interval.family_size < len(intervals):
            raise ValueError("confidence family omits evaluated policies")
        if (interval.family_error, interval.family_size) != (base.family_error, base.family_size):
            raise ValueError("intervals must use one simultaneous contract")
    eligible = [name for name, value in intervals.items()
                if name != baseline and value.lower > base.upper + margin]
    chosen = min(eligible, key=lambda name: (-intervals[name].lower, name)) if eligible else baseline
    return {"chosen": chosen, "promoted": chosen != baseline,
            "certified_lower_gap": intervals[chosen].lower - base.upper if eligible else 0.0,
            "scope": "offline frozen-policy selection; floating point bounds"}


def clairvoyant_upper_bound(path_returns: Sequence[Sequence[float]], eta: float,
                            probabilities: Sequence[float], minimum_extra_cost: float):
    """Optimistic impossibility diagnostic; NEVER deployable teacher labels.

    Rows share one coupled outcome space. Returns include generation costs.
    Every candidate controller selects an available output path and pays at
    least minimum_extra_cost on every outcome beyond those path costs.
    """
    if not path_returns or not math.isfinite(minimum_extra_cost) or minimum_extra_cost < 0:
        raise ValueError("invalid path set or extra cost lower bound")
    n = len(probabilities)
    if any(len(row) != n for row in path_returns):
        raise ValueError("paths must share aligned coupled outcomes")
    fixed = tuple(ce(row, eta, probabilities) for row in path_returns)
    oracle = ce(tuple(max(row[j] for row in path_returns) for j in range(n)), eta, probabilities)
    bound = oracle - minimum_extra_cost - max(fixed)
    return {"best_fixed": max(fixed), "clairvoyant": oracle,
            "maximum_possible_controller_gap": bound, "cannot_beat_fixed": bound <= 0}

