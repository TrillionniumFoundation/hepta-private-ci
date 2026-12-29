"""Independent exact references for tiny synthetic qualifications only.

Whole-argument degree128 Fraction series, without the production fixed-point
recurrence or reduction/squaring; logarithms use an independent atanh series.
"""
from fractions import Fraction as Q
from exact_core import Interval, Refused


def _bound(x):
    if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > 131072:
        raise Refused("Independent Fraction reference bit bound")
    return x


def exp_reference(x, tick):
    if type(x) is not Q or abs(x) > 16:
        raise Refused("Independent finite exp reference domain")
    a, term, total = abs(x), Q(1), Q(1)
    for k in range(1, 129):
        tick("reference_whole_exp_term")
        term = _bound(term * a / k)
        total = _bound(total + term)
    next_term = _bound(term * a / 129)
    tail = _bound(next_term / (1 - a / 130))
    result = Interval(total, _bound(total + tail))
    if x < 0:
        result = Interval(1 / result.hi, 1 / result.lo)
    return result


def _log_point(x, tick):
    if not Q(1, 8) <= x <= 4:
        raise Refused("Independent log reference [1/8,4] domain")
    t = (x - 1) / (x + 1)
    power, total = t, Q(0)
    for k in range(96):
        tick("reference_log_atanh_term")
        total = _bound(total + 2 * power / (2*k+1))
        power = _bound(power * t * t)
    tail = _bound(2 * abs(power) / (193 * (1-t*t)))
    # The independent series internally retains the large exact fractions.
    # Its published enclosure is rounded outwards only at this final boundary,
    # so it does not silently violate the production Interval bit admission.
    s = 1 << 192
    lo, hi = total-tail, total+tail
    return Interval(Q((lo.numerator*s)//lo.denominator, s),
                    Q(-((-hi.numerator*s)//hi.denominator), s))


def log_reference(interval, tick):
    # Quantize only outwards to bound the independent large rational powers.
    s = 1 << 192
    low = Q((interval.lo.numerator*s)//interval.lo.denominator, s)
    high = Q(-((-interval.hi.numerator*s)//interval.hi.denominator), s)
    return Interval(_log_point(low, tick).lo, _log_point(high, tick).hi)


def ce_reference(values, weights, tick):
    terms = tuple(exp_reference(-4*q, tick) for q in values)
    mass = Interval(sum((w*t.lo for w,t in zip(weights,terms)),Q()),
                    sum((w*t.hi for w,t in zip(weights,terms)),Q()))
    log = log_reference(mass,tick)
    return Interval(-log.hi/4,-log.lo/4)


def candidate_from_reference(interval):
    q = (interval.lo+interval.hi)/2
    return Q((q.numerator*(1<<48))//q.denominator,1<<48)
