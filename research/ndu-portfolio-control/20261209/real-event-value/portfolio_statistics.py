"""Whole-family comparison of an event-dependent choice against all static mixtures."""

from fractions import Fraction as F
import math


def risk(record, policy):
    """Averaging over action randomization here is exact for this paired block."""
    left, right = (policy[b] for b in record["bits"])
    k00, k01, k10, k11 = map(F.from_float, record["cross_kernel"])
    target0, target1 = record["target_expectations"]
    t00, t01 = map(F.from_float, target0)
    t10, t11 = map(F.from_float, target1)
    return ((1-left)*(1-right)*k00 + (1-left)*right*k01
            + left*(1-right)*k10 + left*right*k11
            - (1-left)*t00 - left*t01 - (1-right)*t10 - right*t11)


def polynomial(records):
    """Recover all six rational coefficients of the bivariate empirical risk."""
    def value(u, v):
        return sum(risk(row, (F(u), F(v))) for row in records) / len(records)
    h = F(1, 2)
    constant = value(0, 0)
    q0 = 2 * (value(1, 0) + constant - 2 * value(h, 0))
    q1 = 2 * (value(0, 1) + constant - 2 * value(0, h))
    lin0 = value(1, 0) - constant - q0
    lin1 = value(0, 1) - constant - q1
    cross = value(1, 1) - constant - lin0 - lin1 - q0 - q1
    coefficients = (constant, lin0, lin1, q0, cross, q1)
    assert evaluate(coefficients, (F(1, 3), F(2, 7))) == value(F(1, 3), F(2, 7))
    return coefficients


def evaluate(coefficients, point):
    c, a, b, d, e, f = coefficients
    x, y = point
    return c + a*x + b*y + d*x*x + e*x*y + f*y*y


def minimize(coefficients, static=False):
    """Exact on the unit box, including indefinite and singular quadratics."""
    _, a, b, d, e, f = coefficients
    candidates = set()
    if static:
        candidates.update([(F(0), F(0)), (F(1), F(1))])
        if d + e + f:
            x = -(a+b)/(2*(d+e+f))
            candidates.add((x, x))
    else:
        for x in (F(0), F(1)):
            for y in (F(0), F(1)):
                candidates.add((x, y))
            if f:
                candidates.add((x, -(b+e*x)/(2*f)))
            if d:
                candidates.add((-(a+e*x)/(2*d), x))
        det = 4*d*f-e*e
        if det:
            candidates.add(((b*e-2*f*a)/det, (a*e-2*d*b)/det))
    feasible = [point for point in candidates if all(0 <= x <= 1 for x in point)]
    return min(feasible, key=lambda point: (evaluate(coefficients, point), point))


def to_dyadic(point):
    return tuple(F(round(x*(1<<48)), 1<<48) for x in point)


def heldout(records, deployed):
    coeff = polynomial(records)
    loss = evaluate(coeff, deployed)
    best_static = minimize(coeff, static=True)
    static_min = evaluate(coeff, best_static)
    # Each static Bernstein coefficient and the fixed dynamic statistic are
    # in [-2,1]. Differences are in [-3,3]. One union bound covers all r.
    halfwidth = 6*math.sqrt(math.log(6/.05)/(2*len(records)))
    gap = float(static_min-loss)
    return {"signed_test_advantage":gap, "sign_convention":"positive favors event-dependent control",
            "empirical_best_static_audio_probability":str(best_static[0]),
            "best_static_minus_frozen_dynamic_95pct_band":[gap-halfwidth,gap+halfwidth],
            "bounded_block_hoeffding_halfwidth":halfwidth,
            "confidence_assumption":"independent representative innovation blocks; PRNG streams approximate this assumption",
            "test_bits":[sum(row["bits"].count(b) for row in records) for b in (0,1)],
            "risk_polynomial":[str(x) for x in coeff],
            "static_empirical_risk_without_common_target_norm":float(static_min),
            "frozen_dynamic_empirical_risk_without_common_target_norm":float(loss)}

