"""Contract rate uncertainty using the shared phase/decay relation.

For 0 < s <= 3/4, g(s)=exp(-s)*cos(2s)/cos(s) is strictly decreasing.
The ratio cancels the unknown common emission accuracy. Evaluation uses exact
rational Taylor remainders, and bisection never interprets overlap as a sign.
"""
from fractions import Fraction

from .endpoint_counts import Interval


def _exp_negative(value):
    term, partial = Fraction(1), Fraction(1)
    for j in range(1, 25):
        term *= -value / j
        partial += term
    error = abs(term * value / 25)
    return Interval(max(Fraction(0), partial - error), min(Fraction(1), partial + error))


def _cosine(value):
    term, partial = Fraction(1), Fraction(1)
    for j in range(1, 15):
        term *= -(value * value) / ((2 * j - 1) * (2 * j))
        partial += term
    error = abs(term * value * value / (29 * 30))
    return Interval(partial - error, partial + error)


def ratio_interval(rate, time):
    """Enclose the exact real ratio at one rational positive rate and time."""
    if (not isinstance(rate, Fraction) or not isinstance(time, Fraction)
            or rate <= 0 or time <= 0 or rate * time > Fraction(3, 4)):
        raise ValueError("positive rational rate*time <= 3/4 required")
    value = rate * time
    decay, once, twice = _exp_negative(value), _cosine(value), _cosine(2 * value)
    if min(decay.lower, once.lower, twice.lower) <= 0:
        raise ArithmeticError("positive analytic domain is not resolved")
    return Interval(decay.lower * twice.lower / once.upper,
                    decay.upper * twice.upper / once.lower)


def monotone_rate_region(q_t, q_2t, *, time=Fraction(1, 2),
                         rate_domain=Interval(Fraction(1, 2), Fraction(3, 2)), steps=36):
    """Return an outer rate interval, without supplying or learning an anchor a.

The same initial observation and nonzero accuracy signal are necessary for
both query probabilities. Joint sensor consistency still needs a separate gate.
"""
    if not isinstance(q_t, Interval) or not isinstance(q_2t, Interval):
        raise ValueError("rational observation intervals required")
    if (not isinstance(time, Fraction) or time <= 0
            or not isinstance(rate_domain, Interval) or rate_domain.lower <= 0
            or rate_domain.upper * time > Fraction(3, 4)):
        raise ValueError("positive known time and bounded monotone rate domain required")
    if type(steps) is not int or not 1 <= steps <= 64:
        raise ValueError("one to 64 fixed bisection steps required")
    if any(q.lower < 0 or q.upper > 1 for q in (q_t, q_2t)):
        raise ValueError("probability intervals must lie in [0,1]")
    half = Fraction(1, 2)
    if q_t.lower <= half:
        return {"status": "unresolved_forecast_denominator"}
    denominator = (q_t.lower - half, q_t.upper - half)
    numerator = (q_2t.lower - half, q_2t.upper - half)
    corners = [a / b for a in numerator for b in denominator]
    observed = Interval(min(corners), max(corners))
    at_low = ratio_interval(rate_domain.lower, time)
    at_high = ratio_interval(rate_domain.upper, time)
    if observed.upper < at_high.lower or observed.lower > at_low.upper:
        return {"status": "family_intersection_empty", "ratio": observed}
    evaluations = 2

    def inverse_bracket(target):
        nonlocal evaluations
        lower, upper = rate_domain.lower, rate_domain.upper
        for _ in range(steps):
            middle = (lower + upper) / 2
            value = ratio_interval(middle, time)
            evaluations += 1
            if value.lower > target:
                lower = middle
            elif value.upper < target:
                upper = middle
            else:
                break
        return Interval(lower, upper)

    lower = inverse_bracket(observed.upper).lower
    upper = inverse_bracket(observed.lower).upper
    if lower > upper:
        return {"status": "family_intersection_empty", "ratio": observed}
    return {"status": "outer_rate_interval", "rate": Interval(lower, upper),
            "ratio": observed, "rational_function_evaluations": evaluations,
            "fixed_bisection_steps": steps, "new_observations": 0,
            "joint_reachability_established": False,
            "exact_weight_identification_established": False}
