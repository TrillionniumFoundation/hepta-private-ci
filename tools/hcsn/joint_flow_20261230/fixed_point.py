"""Q31 stochastic-kernel construction and the complete native-flow error bill."""

from fractions import Fraction as F

from tools.hcsn.drift_weight_program_20261230.interval import Interval, exp, point, sqrt
from .model import RATE, SIZE, count, exact, uniformization
from .solver import Distribution, MAX_TIME, RISK, TERMS, intersect, payoff, probability

SCALE = 1 << 31
ROUNDING_L1 = F(40, 9*SCALE)


def largest_remainder(values):
    if len(values) != SIZE or min(values) < 0 or sum(values, F()) != 1:
        raise ValueError("largest remainder requires a nine-coordinate probability")
    scaled = tuple(x*SCALE for x in values)
    floors = tuple(x.numerator//x.denominator for x in scaled)
    residuals = tuple(x-y for x, y in zip(scaled, floors))
    remainder = SCALE-sum(floors)
    if not 0 <= remainder < SIZE:
        raise ArithmeticError("invalid largest-remainder mass")
    order = sorted(range(SIZE), key=lambda j: (-residuals[j], j))
    chosen = set(order[:remainder])
    result = tuple(value+(j in chosen) for j, value in enumerate(floors))
    return result, remainder


def kernel(generator, *, counters=None):
    count(counters, "quantized_kernel_attempts")
    intervals, _ = uniformization(generator)
    centers, rows, errors = [], [], []
    for i, row in enumerate(intervals):
        center = [x.midpoint if j != i else F() for j, x in enumerate(row)]
        center[i] = 1-sum(center, F())
        rounded, _ = largest_remainder(center)
        error = sum((max(abs(F(q, SCALE)-x.lo), abs(F(q, SCALE)-x.hi))
                     for q, x in zip(rounded, row)), F())
        centers.append(tuple(center))
        rows.append(rounded)
        errors.append(error)
    count(counters, "quantized_kernel_completed")
    return {"matrix": tuple(rows), "row_errors": tuple(errors),
            "kernel_l1_error": max(errors), "rounding_l1_upper": ROUNDING_L1,
            "center_matrix": tuple(centers)}


def payoff_brackets(values):
    def bounds(value):
        scaled = value*SCALE
        low = scaled.numerator//scaled.denominator
        high = -((-scaled.numerator)//scaled.denominator)
        return low, high
    first = tuple(bounds(x) for x in values)
    second = tuple(bounds(x*x) for x in values)
    return {"first_lo": tuple(x[0] for x in first), "first_hi": tuple(x[1] for x in first),
            "second_lo": tuple(x[0] for x in second), "second_hi": tuple(x[1] for x in second)}


def flow(generator, initial, duration, step, *, counters=None):
    """Verify an explicitly supplied Q31 backend; the caller binds its identity.

Passing python_step does not constitute native HIA execution.
"""
    count(counters, "fixed_point_flow_attempts")
    initial = probability(initial)
    exact(duration, "duration")
    if not 0 < duration <= MAX_TIME:
        raise ValueError("duration must lie in (0,8]")
    prepared = kernel(generator, counters=counters)
    matrix = prepared["matrix"]
    p, _ = largest_remainder(initial)
    error0 = sum((abs(x-F(q, SCALE)) for x, q in zip(initial, p)), F())
    history = [p]
    for _ in range(TERMS):
        count(counters, "fixed_point_step_attempts")
        actual = step(p, matrix)
        count(counters, "fixed_point_step_completed")
        nums = tuple(sum(p[i]*matrix[i][j] for i in range(SIZE)) for j in range(SIZE))
        expected, remainder = largest_remainder(tuple(F(x, SCALE*SCALE) for x in nums))
        count(counters, "integer_reference_multiply_pairs", SIZE*SIZE)
        if (type(actual) is not dict or type(actual.get("remainder")) is not int
                or type(actual.get("numerators")) is not tuple
                or type(actual.get("rounded")) is not tuple
                or any(type(x) is not int for x in actual["numerators"]+actual["rounded"])
                or actual["numerators"] != nums or actual["rounded"] != expected
                or actual["remainder"] != remainder):
            raise ArithmeticError("Q31 backend differs from exact integer arithmetic")
        count(counters, "fixed_point_step_verified")
        p = actual["rounded"]
        history.append(p)
    x = RATE*duration
    weight = exp(-x, counters=counters)
    poisson = [weight]
    total = tuple(weight*F(q, SCALE) for q in history[0])
    for n, row in enumerate(history[1:], 1):
        weight *= x/n
        poisson.append(weight)
        total = tuple(a+weight*F(q, SCALE) for a, q in zip(total, row))
    tail = weight.hi*x/(TERMS+1)/(1-x/(TERMS+2))
    error = min(F(2), error0+x*(prepared["kernel_l1_error"]+ROUNDING_L1))
    bounds = tuple(intersect(Interval(a.lo-error/2, a.hi+error/2+tail), F(), F(1)) for a in total)
    origin = {"weights": generator.weights, "external": generator.external,
              "initial": initial, "duration": duration, "joint": True,
              "method": "verified_Q31_backend_and_outward_Poisson_weights"}
    count(counters, "fixed_point_flow_completed")
    return {"distribution": Distribution(bounds, (), tail, (), TERMS, origin),
            "history": tuple(history), "poisson_weights": tuple(poisson),
            "kernel": prepared, "initial_l1_error": error0,
            "finite_flow_l1_error": error, "tail": tail}


def python_step(p, matrix):
    """Exact-integer control backend, never labelled native."""
    nums = tuple(sum(p[i]*matrix[i][j] for i in range(SIZE)) for j in range(SIZE))
    rounded, remainder = largest_remainder(tuple(F(x, SCALE*SCALE) for x in nums))
    return {"numerators": nums, "rounded": rounded, "remainder": remainder}


def bounded_moments(result, values, dot, *, counters=None):
    """Combine four dot-product brackets with the full flow and tail bounds."""
    count(counters, "fixed_point_moment_attempts")
    if len(result["history"]) != TERMS+1 or len(result["poisson_weights"]) != TERMS+1:
        raise ValueError("history and Poisson weights must each contain 193 entries")
    values = payoff(values)
    lo, hi = min(values), max(values)
    span = hi-lo
    prepared = payoff_brackets(values)
    accumulated = {name: point(F()) for name in prepared}
    for p, weight in zip(result["history"], result["poisson_weights"]):
        for name, y in prepared.items():
            count(counters, "fixed_point_dot_attempts")
            actual = dot(p, y)
            count(counters, "fixed_point_dot_completed")
            expected = sum(a*b for a, b in zip(p, y))
            count(counters, "integer_reference_multiply_pairs", SIZE)
            if type(actual) is not int or actual != expected:
                raise ArithmeticError("Q31 dot backend differs from exact integer arithmetic")
            count(counters, "fixed_point_dot_verified")
            accumulated[name] += weight*F(actual, SCALE*SCALE)
    error, tail = result["finite_flow_l1_error"], result["tail"]
    mean = intersect(Interval(accumulated["first_lo"].lo-span*error/2,
                              accumulated["first_hi"].hi+span*error/2+hi*tail), lo, hi)
    second = intersect(Interval(accumulated["second_lo"].lo-(hi*hi-lo*lo)*error/2,
                                accumulated["second_hi"].hi+(hi*hi-lo*lo)*error/2+hi*hi*tail), lo*lo, hi*hi)
    variance = intersect(second-mean.square(), F(), span*span/4)
    functional = mean-RISK*(sqrt(F(1)+variance, counters=counters)-F(1))
    count(counters, "fixed_point_moment_completed")
    return {"mean": mean, "second": second, "variance": variance, "F": functional,
            "payoff_q31_brackets": prepared, "range": span,
            "scope": "joint finite CTMC values only; no native derivative claim"}


def python_dot(p, y):
    """Exact-integer dot control, never labelled native."""
    return sum(a*b for a, b in zip(p, y))
