"""Outward uniformization and all eight responses of the finite joint CTMC."""

from dataclasses import dataclass
from fractions import Fraction as F

from tools.hcsn.drift_weight_program_20261230.interval import Interval, exp, point, sqrt
from .model import PARAMETERS, RATE, SIZE, count, exact, uniformization

TERMS, MAX_TIME, RISK = 192, F(8), F(1, 10)


def probability(value):
    if type(value) is not tuple or len(value) != SIZE:
        raise ValueError("nine exact initial probabilities are required")
    if any(exact(x, "probability") < 0 for x in value) or sum(value, F()) != 1:
        raise ValueError("initial probabilities must be nonnegative with exact mass one")
    return value


def payoff(value):
    if type(value) is not tuple or len(value) != SIZE:
        raise ValueError("nine exact payoff values are required")
    if any(not 0 <= exact(x, "payoff") <= 1 for x in value):
        raise ValueError("payoff must lie in [0,1]")
    return value


def matvec(vector, matrix, *, counters=None):
    count(counters, "interval_matvec_calls")
    result = [point(F()) for _ in range(SIZE)]
    for i, x in enumerate(vector):
        for j, y in enumerate(matrix[i]):
            if y.lo or y.hi:
                result[j] += x*y
                count(counters, "interval_matvec_nonzero_products")
    return tuple(result)


def intersect(value, lower, upper):
    lo, hi = max(value.lo, lower), min(value.hi, upper)
    if lo > hi:
        raise ArithmeticError("proved-domain intersection is empty")
    return Interval(lo, hi)


@dataclass(frozen=True)
class Distribution:
    p: tuple
    dp: tuple
    tail: F
    derivative_tail: tuple
    terms: int
    origin: dict


def propagate(generator, initial, duration, *, counters=None):
    count(counters, "propagation_attempts")
    initial = probability(initial)
    exact(duration, "duration")
    if not 0 < duration <= MAX_TIME:
        raise ValueError("duration must lie in (0,8]")
    matrix, derivative = uniformization(generator)
    x = RATE*duration
    p = tuple(point(a) for a in initial)
    dp = tuple(tuple(point(F()) for _ in range(SIZE)) for _ in range(PARAMETERS))
    weight = exp(-x, counters=counters)
    total = tuple(weight*a for a in p)
    tangent = tuple(tuple(point(F()) for _ in range(SIZE)) for _ in range(PARAMETERS))
    for n in range(1, TERMS+1):
        next_p = matvec(p, matrix, counters=counters)
        next_dp = []
        for k in range(PARAMETERS):
            left = matvec(dp[k], matrix, counters=counters)
            right = matvec(p, derivative[k], counters=counters)
            next_dp.append(tuple(a+b for a, b in zip(left, right)))
        p, dp = next_p, tuple(next_dp)
        weight = weight*(x/n)
        total = tuple(a+weight*b for a, b in zip(total, p))
        tangent = tuple(tuple(a+weight*b for a, b in zip(old, new))
                        for old, new in zip(tangent, dp))
        count(counters, "uniformization_power_steps")
    tail = weight.hi*x/(TERMS+1)/(1-x/(TERMS+2))
    derivative_tail = tuple((a/RATE)*x*(weight.hi+tail) for a in generator.a)
    bounded_p = tuple(intersect(Interval(a.lo, a.hi+tail), F(), F(1)) for a in total)
    bounded_dp = tuple(tuple(Interval(a.lo-e, a.hi+e) for a in row)
                       for row, e in zip(tangent, derivative_tail))
    count(counters, "propagation_completed")
    origin = {"weights": generator.weights, "external": generator.external,
              "initial": initial, "duration": duration, "joint": True,
              "method": "Q192_uniformization"}
    return Distribution(bounded_p, bounded_dp, tail, derivative_tail, TERMS, origin)


def moments(distribution, values, *, counters=None):
    count(counters, "moment_attempts")
    values = payoff(values)
    lo, hi = min(values), max(values)
    span, center = hi-lo, (lo+hi)/2
    center2 = (lo*lo+hi*hi)/2
    mean = intersect(sum((p*y for p, y in zip(distribution.p, values)), point(F())), lo, hi)
    second = intersect(sum((p*y*y for p, y in zip(distribution.p, values)), point(F())), lo*lo, hi*hi)
    variance = intersect(second-mean.square(), F(), span*span/4)
    root = sqrt(F(1)+variance, counters=counters)
    functional = mean-RISK*(root-F(1))
    derivatives = []
    for row in distribution.dp:
        dm = sum((p*(y-center) for p, y in zip(row, values)), point(F()))
        dq = sum((p*(y*y-center2) for p, y in zip(row, values)), point(F()))
        dv = dq-2*mean*dm
        derivatives.append({"mean": dm, "second": dq, "variance": dv,
                            "F": dm-RISK*dv/(2*root)})
    count(counters, "moment_completed")
    return {"mean": mean, "second": second, "variance": variance,
            "F": functional, "derivatives": tuple(derivatives), "range": span,
            "origin": dict(distribution.origin, payoff=values)}


def product_of_marginals(distribution):
    first = tuple(sum(distribution.p[3*i:3*i+3], point(F())) for i in range(3))
    second = tuple(sum((distribution.p[3*i+j] for i in range(3)), point(F())) for j in range(3))
    derivatives = []
    for row in distribution.dp:
        df = tuple(sum(row[3*i:3*i+3], point(F())) for i in range(3))
        ds = tuple(sum((row[3*i+j] for i in range(3)), point(F())) for j in range(3))
        derivatives.append(tuple(df[i]*second[j]+first[i]*ds[j] for i in range(3) for j in range(3)))
    return Distribution(tuple(first[i]*second[j] for i in range(3) for j in range(3)),
                        tuple(derivatives), F(), (F(),)*PARAMETERS, distribution.terms,
                        dict(distribution.origin, joint=False, method="product_of_exact_marginals"))


def product_distance(distribution):
    product = product_of_marginals(distribution)
    lower, upper = F(), F()
    for p, q in zip(distribution.p, product.p):
        difference = p-q
        lower += F() if difference.lo <= 0 <= difference.hi else min(abs(difference.lo), abs(difference.hi))
        upper += difference.max_abs
    return Interval(lower/2, upper/2)
