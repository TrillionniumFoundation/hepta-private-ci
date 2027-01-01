"""Exact long-pattern oracle: run compositions and independent polynomial integrals."""
from fractions import Fraction
from math import comb
from path_oracle import moment

MAX_HORIZON = 64
MAX_BITS = 4096


def exact_int(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(name)
    return value


def bounded(value):
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_BITS:
        raise ArithmeticError("exact oracle fraction bit budget")
    return value


def observations(t, kind, first, last=None):
    exact_int(t, 0, MAX_HORIZON, "horizon")
    exact_int(first, 0, 1, "first")
    if kind not in ("constant", "alternating"):
        raise ValueError("pattern")
    if last is not None:
        exact_int(last, 0, 1, "last")
        if t == 0:
            raise ValueError("empty pattern has no last symbol")
    result = [first ^ ((i & 1) if kind == "alternating" else 0) for i in range(t)]
    if last is not None:
        result[-1] = last
    return tuple(result)


def choose(n, k):
    return comb(n, k) if 0 <= k <= n else 0


def compositions(total, runs):
    if runs == 0:
        return int(total == 0)
    return choose(total - 1, runs - 1) if total >= runs >= 1 else 0


def zero_count(t, sign, flips, correct):
    if not 0 <= correct <= t or not 0 <= flips < t:
        return 0
    runs = flips + 1
    start = sign ^ (flips & 1)
    zero_runs = runs // 2 + int((runs & 1) and start == 0)
    return compositions(correct, zero_runs) * compositions(t - correct, runs - zero_runs)


def counts(t, kind, first, last=None):
    """No propagation of a preceding count table."""
    observations(t, kind, first, last)
    if t == 0:
        return {(0, 0, 0): 1, (1, 0, 0): 1}
    base_last = first ^ (((t - 1) & 1) if kind == "alternating" else 0)
    changed = last is not None and last != base_last
    out = {}
    for sign in (0, 1):
        for flips in range(t):
            for correct in range(t + 1):
                adjusted = correct + ((1 if sign == base_last else -1) if changed else 0)
                n = zero_count(t, sign ^ base_last,
                               t - 1 - flips if kind == "alternating" else flips, adjusted)
                if n:
                    out[(sign, flips, correct)] = n
    return out


def validate_shapes(shapes):
    if type(shapes) is not tuple or len(shapes) != 4:
        raise ValueError("four immutable shapes")
    for x in shapes:
        exact_int(x, 1, 8, "shape")


def integrated_joint(t, kind, first, shapes, last=None):
    """Unnormalised observation-and-latent probability including the prior normalizer."""
    validate_shapes(shapes)
    ns = counts(t, kind, first, last)
    if t == 0:
        return {key: Fraction(1, 2) for key in ns}
    pa, pb, ha, hb = shapes
    p = [bounded(moment(pa, pb, c, t - c, True)) for c in range(t + 1)]
    h = [bounded(moment(ha, hb, f, t - 1 - f, False)) for f in range(t)]
    scale = 2 * moment(pa, pb, 0, 0, True) * moment(ha, hb, 0, 0, False)
    return {key: bounded(n * p[key[2]] * h[key[1]] / scale) for key, n in ns.items()}


def snapshot(t, kind, first, shapes):
    """At t>0, forecast is for observation t, before seeing it; summary is after t."""
    exact_int(t, 1, MAX_HORIZON, "snapshot horizon")
    raw = integrated_joint(t, kind, first, shapes)
    evidence = bounded(sum(raw.values(), Fraction()))
    joint = {key: bounded(w / evidence) for key, w in raw.items()}
    previous = bounded(sum(integrated_joint(t - 1, kind, first, shapes).values(), Fraction()))
    actual_last = observations(t, kind, first)[-1]
    plus_mass = evidence if actual_last == 1 else bounded(sum(
        integrated_joint(t, kind, first, shapes, last=1).values(), Fraction()))
    pa, pb, ha, hb = shapes
    p = [bounded(moment(pa, pb, c + 1, t - c, True) /
                 moment(pa, pb, c, t - c, True)) for c in range(t + 1)]
    h = [bounded(moment(ha, hb, f + 1, t - 1 - f, False) /
                 moment(ha, hb, f, t - 1 - f, False)) for f in range(t)]
    plus = mean_p = mean_h = mean_pz = mean_hz = mean_ph = Fraction()
    for (sign, flips, correct), w in joint.items():
        z = 2 * sign - 1
        plus += w * sign
        mean_p += w * p[correct]
        mean_h += w * h[flips]
        mean_pz += w * p[correct] * z
        mean_hz += w * h[flips] * z
        mean_ph += w * p[correct] * h[flips]
    mean_z = 2 * plus - 1
    values = dict(evidence=evidence, step_evidence=evidence / previous,
                  step_forecast_plus=plus_mass / previous,
                  posterior_plus=plus, posterior_p_mean=mean_p, posterior_h_mean=mean_h,
                  covariance_p_sign=mean_pz - mean_p * mean_z,
                  covariance_h_sign=mean_hz - mean_h * mean_z,
                  covariance_p_h=mean_ph - mean_p * mean_h)
    for value in values.values():
        bounded(value)
    return dict(joint=joint, **values)
