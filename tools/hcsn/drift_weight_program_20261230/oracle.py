"""Strict real enclosures of two fixed b=0 renewal readouts and tangents.

Only a=0 and a=-1/4 are accepted; x=1/2, sigma=3/4, T=2, r=1/4,
and the finite event count K=8 are fixed.  M is the expected event count.
Ma and Mb are its calendar-drift derivatives for mu(t)=a+b*t/T at b=0.
The returned per-event Fb values are cumulative-probability derivatives,
not terminal-density derivatives.

The formulas are those of NONAUTONOMOUS_CUMULATIVE_TANGENT.zh.md
(SHA256 b29ce863b4dbf220c63f7e88c5336d70a86e0756c95e17f86127c42848f806ad).
The a=0 branch uses its removable-limit formula.  This program uses no
quadrature, float conversion, finite difference, Torch, or model training.
It makes no numerical evaluation at import time.  All rational arguments
q passed to erfc are formed by exact parameter squaring before any root.
"""

from fractions import Fraction

from .interval import (
    ARITHMETIC_PROFILE,
    erfc_signed_square,
    exp,
    new_counters as interval_counters,
    pi,
    point,
    sqrt,
)


SCHEMA = "hepta.hcsn.drift-weight-interval-oracle.v1"
X = Fraction(1, 2)
SIGMA = Fraction(3, 4)
SIGMA_SQUARED = SIGMA * SIGMA
T = Fraction(2)
R = Fraction(1, 4)
K = 8
SUPPORTED_A = (Fraction(0), Fraction(-1, 4))


def new_counters():
    result = interval_counters()
    result.update(evaluate_attempts=0, evaluate_completed=0,
                  event_term_attempts=0, event_term_completed=0)
    return result


def _count(counters, name):
    counters[name] = counters.get(name, 0) + 1


def _sign(value):
    return 1 if value > 0 else (-1 if value < 0 else 0)


def _term(a, n, normalizer, counters):
    _count(counters, "event_term_attempts")
    y = n * X
    c = (n - 1) * R
    u = T - c
    # All quantities here remain exact Fraction, including the signed
    # numerators and the squares of the standardized erfc arguments.
    left_numerator = y + a * u
    right_numerator = y - a * u
    denominator = 2 * SIGMA_SQUARED * u
    q_left = left_numerator * left_numerator / denominator
    q_right = right_numerator * right_numerator / denominator
    q_tail = y * y / denominator
    root_u = sqrt(u, counters=counters)

    if a == 0:
        probability = erfc_signed_square(1, q_tail, counters=counters)
        derivative_a = (-y / SIGMA_SQUARED) * probability
        phi = normalizer * exp(-q_tail, counters=counters)
        h0 = (2 * y / SIGMA) * root_u * phi
        derivative_b = (-y / (4 * T * SIGMA_SQUARED)) * (
            h0 + (u + 2 * c - y * y / SIGMA_SQUARED) * probability
        )
    else:
        first_cdf = erfc_signed_square(_sign(left_numerator), q_left, counters=counters) / 2
        second_cdf = erfc_signed_square(_sign(right_numerator), q_right, counters=counters) / 2
        reflected_cdf = exp(-2 * a * y / SIGMA_SQUARED, counters=counters) * second_cdf
        probability = first_cdf + reflected_cdf
        derivative_a = (-2 * y / SIGMA_SQUARED) * reflected_cdf
        tail_factor = exp(
            -a * y / SIGMA_SQUARED - a * a * u / (2 * SIGMA_SQUARED),
            counters=counters,
        ) * erfc_signed_square(1, q_tail, counters=counters)
        phi_left = normalizer * exp(-q_left, counters=counters)
        derivative_b = (
            (c + y / a + SIGMA_SQUARED / (a * a)) * derivative_a
            + (2 * y / (a * SIGMA)) * root_u * phi_left
            + (y / (a * a)) * tail_factor
        ) / (2 * T)

    result = {
        "n": n, "y": y, "u": u, "c": c,
        "F": probability, "Fa": derivative_a, "Fb": derivative_b,
        "erfc_arguments": {
            "left_sign": _sign(left_numerator), "left_square": q_left,
            "right_sign": _sign(right_numerator), "right_square": q_right,
            "tail_sign": 1, "tail_square": q_tail,
        },
    }
    _count(counters, "event_term_completed")
    return result


def evaluate(a, *, counters=None):
    """Return M/Ma/Mb/curvature intervals for one of the two fixed points.

    Invalid parameter type or value is rejected before every mathematical
    primitive; only evaluate_attempts increases.  Supplied counters are
    cumulative.  execution_counts in the returned record is this call's
    delta, including its evaluate entry and all nested primitive entries.
    Source identity is bound externally by the frozen qualification
    protocol, not inferred from the mutable returned dictionary.
    """
    work = new_counters() if counters is None else counters
    before = {name: work.get(name, 0) for name in new_counters()}
    _count(work, "evaluate_attempts")
    if type(a) is not Fraction:
        raise TypeError("a must be an exact Fraction")
    if a not in SUPPORTED_A:
        raise ValueError("only a=0 and a=-1/4 at b=0 are supported")

    normalizer = Fraction(1) / sqrt(Fraction(2) * pi(counters=work), counters=work)
    terms = [_term(a, n, normalizer, work) for n in range(1, K + 1)]
    m = point(Fraction(0))
    ma = point(Fraction(0))
    mb = point(Fraction(0))
    for term in terms:
        m = m + term["F"]
        ma = ma + term["Fa"]
        mb = mb + term["Fb"]
    curvature = (Fraction(K) / SIGMA_SQUARED) * normalizer * exp(Fraction(-1, 2), counters=work)
    _count(work, "evaluate_completed")
    return {
        "schema": SCHEMA,
        "a": a,
        "parameters": {"x": X, "sigma": SIGMA, "T": T, "r": R, "K": K, "a": a, "b": Fraction(0)},
        "M": m, "Ma": ma, "Mb": mb, "curvature": curvature,
        "terms": terms,
        "arithmetic_profile": dict(ARITHMETIC_PROFILE),
        "execution_counts": {name: work.get(name, 0) - before[name] for name in before},
        "scope": "strict rational outward enclosures at two fixed b=0 points; no edited-point value or training claim",
    }
