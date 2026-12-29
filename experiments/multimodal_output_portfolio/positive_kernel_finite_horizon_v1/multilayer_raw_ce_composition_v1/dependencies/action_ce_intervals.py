"""Exact rational enclosures for the fixed five-action CE (eta = 4).

Evaluate real expressions defined by retained input words. Do not reproduce
the production floating-point graph, infer policies, evaluate targets, or
validate physical error premises. Public numerical inputs are Fraction.
"""
from dataclasses import dataclass
from fractions import Fraction as F
import struct

ROUND_BITS = 192
SERIES_TERMS = 64
MAX_EXP_ARGUMENT = F(64)
ETA = F(4)


def _q(value, name):
    if type(value) is not F:
        raise TypeError(name + " must be an exact Fraction")
    return value


@dataclass(frozen=True)
class Interval:
    lo: F
    hi: F

    def __post_init__(self):
        _q(self.lo, "lower endpoint")
        _q(self.hi, "upper endpoint")
        if self.lo > self.hi:
            raise ValueError("reversed interval")


def _point(x):
    return Interval(x, x)


def _outward(lo, hi):
    scale = 1 << ROUND_BITS
    low = lo * scale
    high = hi * scale
    return Interval(F(low.numerator // low.denominator, scale),
                    F(-((-high.numerator) // high.denominator), scale))


def _add(a, b):
    return Interval(a.lo + b.lo, a.hi + b.hi)


def _sub(a, b):
    return Interval(a.lo - b.hi, a.hi - b.lo)


def _scale(a, q):
    return (Interval(q * a.lo, q * a.hi) if q >= 0
            else Interval(q * a.hi, q * a.lo))


def _intersect(a, lo, hi):
    """Intersect only with a separately proved mathematical range."""
    return Interval(max(a.lo, lo), min(a.hi, hi))


def decode_binary64_word(word):
    """Canonical 16 lowercase hex digits, big-endian IEEE-754 bit pattern.

    Exact input decoding, not decimal rounding or an exp/log oracle. Signed
    zeros map to real zero; retain the original word separately. Reject NaN
    and infinities. Finite subnormal words are allowed.
    """
    if (type(word) is not str or len(word) != 16
            or any(c not in "0123456789abcdef" for c in word)):
        raise ValueError("canonical 16-digit binary64 word required")
    bits = int(word, 16)
    if ((bits >> 52) & 2047) == 2047:
        raise ValueError("finite binary64 words only")
    value = struct.unpack(">d", bytes.fromhex(word))[0]
    numerator, denominator = value.as_integer_ratio()
    return F(numerator, denominator)


def _exp_nonnegative(x):
    if x == 0:
        return _point(F(1))
    y = x
    squarings = 0
    while y > F(1, 2):
        y /= 2
        squarings += 1
    term = total = F(1)
    for k in range(1, SERIES_TERMS + 1):
        term = term * y / k
        total += term
    first_omitted = term * y / (SERIES_TERMS + 1)
    ratio_upper = y / (SERIES_TERMS + 2)
    tail_upper = first_omitted / (1 - ratio_upper)
    result = _outward(total, total + tail_upper)
    for _ in range(squarings):
        result = _outward(result.lo * result.lo, result.hi * result.hi)
    return result


def exp_point(x):
    """Enclose exp(x) for exact |x| <= 64; no floating transcendentals."""
    _q(x, "exponent")
    if abs(x) > MAX_EXP_ARGUMENT:
        raise ValueError("exponent outside the declared [-64,64] domain")
    if x >= 0:
        return _exp_nonnegative(x)
    positive = _exp_nonnegative(-x)
    return _outward(1 / positive.hi, 1 / positive.lo)


def _log_unit(y):
    if not F(1) <= y <= F(2):
        raise ValueError("unit-range logarithm requires 1 <= y <= 2")
    z = (y - 1) / (y + 1)
    z2 = z * z
    power = z
    total = F()
    for j in range(SERIES_TERMS):
        total += 2 * power / (2 * j + 1)
        power *= z2
    tail_upper = 2 * power / ((2 * SERIES_TERMS + 1) * (1 - z2))
    return _outward(total, total + tail_upper)


def log_point(x):
    """Enclose log(x), x an exact positive rational, by the atanh series."""
    _q(x, "logarithm argument")
    if x <= 0:
        raise ValueError("logarithm requires an exact positive rational")
    k = x.numerator.bit_length() - x.denominator.bit_length()
    two_k = F(1 << k) if k >= 0 else F(1, 1 << (-k))
    y = x / two_k
    while y < 1:
        y *= 2
        k -= 1
    while y >= 2:
        y /= 2
        k += 1
    return _add(_log_unit(y), _scale(_log_unit(F(2)), F(k)))


def logsumexp_enclosure(values):
    """One to five exact terms; span <= 64. Retain every exp enclosure."""
    if type(values) is not tuple or not 1 <= len(values) <= 5:
        raise ValueError("one to five exact exponent terms required")
    for value in values:
        _q(value, "logsumexp term")
    shift = max(values)
    if shift - min(values) > MAX_EXP_ARGUMENT:
        raise ValueError("logsumexp span exceeds the declared 64 bound")
    if len(values) == 1:
        exps = (_point(F(1)),)
        total = _point(F(1))
        logarithm = _point(F())
        result = _point(shift)
    else:
        exps = tuple(exp_point(value - shift) for value in values)
        total = Interval(sum((e.lo for e in exps), F()),
                         sum((e.hi for e in exps), F()))
        logarithm = Interval(log_point(total.lo).lo,
                             log_point(total.hi).hi)
        result = _add(_point(shift), logarithm)
    return {
        "terms": values, "shift": shift,
        "shifted_exp_intervals": exps,
        "positive_sum_interval": total,
        "log_positive_sum_interval": logarithm,
        "result": result,
    }


def _five_q(values, name, *, nonnegative=False):
    if type(values) is not tuple or len(values) != 5:
        raise ValueError(name + " must be an explicit five-tuple")
    for value in values:
        _q(value, name)
        if nonnegative and value < 0:
            raise ValueError(name + " must be nonnegative")


def action_ce_intervals(*, values, log_masses, errors, allowed):
    """Normalized fixed-log law, raw CE, gap and posterior error envelope.

    None is the sole representation of an excluded log-mass. Never infer a
    policy from values, modify saved words, or equate exp(log_masses) with
    a separately saved policy array. Errors need external justification.
    """
    _five_q(values, "values")
    _five_q(errors, "action error bounds", nonnegative=True)
    if (type(allowed) is not tuple or len(allowed) != 5
            or any(type(a) is not bool for a in allowed) or not allowed[0]):
        raise ValueError("five feasible-action flags including Stop required")
    if type(log_masses) is not tuple or len(log_masses) != 5:
        raise ValueError("five explicit finite-or-None log-masses required")
    support = tuple(log_mass is not None for log_mass in log_masses)
    if not any(support) or any(s and not a for s, a in zip(support, allowed)):
        raise ValueError("nonempty policy support must be feasible")
    active = tuple(a for a in range(5) if support[a])
    for a in active:
        _q(log_masses[a], "supported log-mass")
    mass = logsumexp_enclosure(tuple(log_masses[a] for a in active))
    center = logsumexp_enclosure(tuple(
        log_masses[a] - ETA * values[a] for a in active))
    lower_values = logsumexp_enclosure(tuple(
        log_masses[a] - ETA * (values[a] - errors[a]) for a in active))
    upper_values = logsumexp_enclosure(tuple(
        log_masses[a] - ETA * (values[a] + errors[a]) for a in active))
    normalized = _scale(_sub(mass["result"], center["result"]), F(1, 4))
    normalized = _intersect(normalized,
                            min(values[a] for a in active),
                            max(values[a] for a in active))
    raw = _scale(center["result"], F(-1, 4))
    offset = _scale(mass["result"], F(1, 4))
    maximum = max(values[a] for a in range(5) if allowed[a])
    gap = _intersect(_sub(_point(maximum), normalized), F(),
                     maximum - min(values[a] for a in active))
    envelope = _scale(_sub(lower_values["result"], center["result"]), F(1, 4))
    envelope = _intersect(envelope,
                         min(errors[a] for a in active),
                         max(errors[a] for a in active))
    box_lower = _scale(_sub(mass["result"], lower_values["result"]), F(1, 4))
    box_upper = _scale(_sub(mass["result"], upper_values["result"]), F(1, 4))
    box_lower = _intersect(box_lower,
                          min(values[a] - errors[a] for a in active),
                          max(values[a] - errors[a] for a in active))
    box_upper = _intersect(box_upper,
                          min(values[a] + errors[a] for a in active),
                          max(values[a] + errors[a] for a in active))
    posterior = tuple(
        Interval(e.lo / center["positive_sum_interval"].hi,
                 e.hi / center["positive_sum_interval"].lo)
        for e in center["shifted_exp_intervals"])
    return {
        "schema": "ndu.b2.action-ce.rational-interval.v1",
        "values": values, "log_masses": log_masses, "errors": errors,
        "allowed": allowed, "support": support, "active_indices": active,
        "eta": ETA, "raw_ce": raw, "normalized_ce": normalized,
        "raw_log_mass_offset": offset, "policy_gap": gap,
        "posterior_error_envelope": envelope,
        "normalized_ce_at_lower_box": box_lower,
        "normalized_ce_at_upper_box": box_upper,
        "center_posterior_weights": posterior,
        "calculation": {"mass": mass, "center": center,
                        "lower_box": lower_values, "upper_box": upper_values},
        "round_bits": ROUND_BITS, "series_terms": SERIES_TERMS,
        "policy_fixed_in_value_comparison": True,
        "law": "exact normalized exponentials of the supplied real log words",
        "physical_action_error_premises_verified": False,
        "production_IEEE_graph_error_verified": False,
        "new_model_target_or_policy_inference": False,
    }


def project_exact(value):
    """Lossless tagged JSON projection of the returned typed graph."""
    if type(value) is F:
        return {"$fraction": [str(value.numerator), str(value.denominator)]}
    if type(value) is Interval:
        return {"$interval": [project_exact(value.lo), project_exact(value.hi)]}
    if type(value) is tuple:
        return {"$tuple": [project_exact(x) for x in value]}
    if type(value) is dict:
        if any(type(k) is not str for k in value):
            raise TypeError("only string-keyed maps are projected")
        return {k: project_exact(v) for k, v in value.items()}
    if value is None or type(value) in (str, bool, int):
        return value
    raise TypeError("unsupported typed return member: " + type(value).__name__)
