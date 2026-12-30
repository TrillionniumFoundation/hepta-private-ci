"""Positive nonuniform spectral memory and interval all-time error bounds.

The constructor implements theta-theory's Q4 at a stated finite A. It does
not turn the asymptotic O(exp(-A)) constant into an assumed finite bound.
The separate verifier bounds the exact functions of the stored F64 values.
"""
import math

import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq

from tools.hcsn.theta_memory_20261229.memory import PositiveMemory


def from_variable_window(A, *, rho=1.0, max_modes=4096):
    """Q4's positive rates/weights, reusing the established memory state API."""
    if not math.isfinite(A) or not 8 <= A <= 48:
        raise ValueError("this F64 constructor supports A in [8, 48]")
    if not math.isfinite(rho) or rho <= 0:
        raise ValueError("positive finite rho required")
    if type(max_modes) is not int or max_modes < 1:
        raise ValueError("positive integer mode budget required")
    factor = math.pi * math.pi / 2

    def density(x, c):
        u = A + c - abs(x) - math.log1p(math.exp(-2 * abs(x)))
        return (u - 0.5 * math.log(u)) / factor

    def phase(x, c):
        return quad(lambda y: density(y, c), 0.0, x,
                    epsabs=2e-12, epsrel=2e-13)[0]

    lower, upper = phase(A, 10.0), phase(A, 11.0)
    half_integer = math.ceil(lower - 0.5) + 0.5
    if not lower <= half_integer <= upper:
        raise ArithmeticError("no endpoint half-integer in the declared c interval")
    count = int(round(2 * half_integer))
    if count > max_modes:
        raise ValueError("requested construction exceeds the mode budget")
    c = brentq(lambda v: phase(A, v) - half_integer, 10.0, 11.0,
               xtol=1e-13, rtol=2e-14)
    positive = [brentq(lambda x: phase(x, c) - k, 0.0, A,
                       xtol=1e-13, rtol=2e-14)
                for k in range(1, count // 2 + 1)]
    nodes = np.array([-x for x in reversed(positive)] + [0.0] + positive)
    weights = np.array([1 / (math.pi * math.cosh(x) * density(x, c)) for x in nodes])
    weights /= weights.sum()
    with np.errstate(over="ignore", under="ignore"):
        rates = np.exp(2 * (nodes + math.log(rho)))
    memory = PositiveMemory(rates, weights, "theta-Q4-variable-v1")
    return memory, {"A": A, "c": c, "rho": rho, "modes": count,
                    "phase_endpoint": phase(A, c),
                    "half_integer_target": half_integer,
                    "maximum_node_phase_residual": float(max(
                        abs(phase(x, c) - k) for k, x in enumerate(positive, 1)
                    )) if positive else 0.0}


def geometric_memory(modes, spacing, *, rho=1.0):
    """Same-size uniform log-rate quadrature, the prior geometric family."""
    if type(modes) is not int or modes < 1 or modes % 2 == 0:
        raise ValueError("positive odd number of modes required")
    if not math.isfinite(spacing) or spacing <= 0:
        raise ValueError("positive finite spacing required")
    if not math.isfinite(rho) or rho <= 0:
        raise ValueError("positive finite rho required")
    x = (np.arange(modes) - modes // 2) * spacing
    e = np.exp(-abs(x))
    weights = e / (1 + e * e)
    weights /= weights.sum()
    with np.errstate(over="ignore", under="ignore"):
        rates = np.exp(2 * (x + math.log(rho)))
    return PositiveMemory(rates, weights, "uniform-log-grid-matched-size-v1")


def _absolute_upper(value):
    return max(abs(value.a), abs(value.b))


def _outward_float(value):
    """Round a nonnegative interval upper endpoint outwards for JSON."""
    return math.nextafter(float(value.b), math.inf)


def _erfcx_interval(ctx, x):
    """erfcx(x), x >= 0, using elementary interval ops and proven remainders.

mpmath's experimental interval erf/erfc is deliberately not called. Below 8,
the convergent erf series is used; above 8 the integrated alternating
expansion has a remainder bounded by its next term, with known sign.
"""
    if x.a < 0:
        raise ValueError("nonnegative erfcx argument required")
    sqrt_pi = ctx.sqrt(ctx.pi)
    if x.b <= 8:
        x2, term, total = x * x, x, x
        multiplier = ctx.exp(x2) * 2 / sqrt_pi
        for n in range(1, 600):
            term *= -x2 / n
            addition = term / (2 * n + 1)
            total += addition
            next_term = term * (-x2 / (n + 1)) / (2 * n + 3)
            bound = _absolute_upper(next_term) * multiplier
            if n > float(x2.b) and bound.b < ctx.mpf("1e-32"):
                raw = ctx.exp(x2) - multiplier * total
                return raw + ctx.mpf([-1, 1]) * bound
        raise ArithmeticError("erfc series did not meet its explicit remainder")
    term, total, x2 = ctx.mpf(1), ctx.mpf(1), x * x
    factor = 1 / (sqrt_pi * x)
    for n in range(1, 300):
        term *= -(2 * n - 1) / (2 * x2)
        remainder = _absolute_upper(term) * factor
        if remainder.b < ctx.mpf("1e-24"):
            correction = ctx.mpf([0, 1]) * term
            return (total + correction) * factor
        total += term
    raise ArithmeticError("asymptotic remainder too wide at this argument")


def uniform_error_enclosure(memory, *, tolerance, rho=1.0,
                            decimal_precision=80, max_points=100000):
    """Interval upper bound for sup_{t>=0}|erfcx(rho sqrt(t))-r_N(t)|.

All stored rates and weights are interpreted as their exact binary64 numbers.
This bounds that mathematical mixture, not all future NumPy or HIA evaluation
rounding. mpmath elementary interval arithmetic is the trusted numeric base.
The returned boolean only compares the outward bound with the supplied target.
"""
    from mpmath.ctx_iv import MPIntervalContext

    if not isinstance(memory, PositiveMemory):
        raise ValueError("PositiveMemory required")
    if not math.isfinite(tolerance) or not 1e-10 <= tolerance <= 0.05:
        raise ValueError("tolerance must lie in [1e-10, .05]")
    if not math.isfinite(rho) or rho <= 0:
        raise ValueError("positive finite rho required")
    if type(decimal_precision) is not int or not 70 <= decimal_precision <= 160:
        raise ValueError("interval decimal precision must lie in [70, 160]")
    if type(max_points) is not int or max_points < 2:
        raise ValueError("integer evaluation budget >= 2 required")
    ctx = MPIntervalContext()
    ctx.dps = decimal_precision
    weights = [ctx.mpf(float(x)) for x in memory.weights]
    rates = [ctx.mpf(float(x)) for x in memory.rates]
    mass, rate_mean = sum(weights), sum(w * r for w, r in zip(weights, rates))
    rho_iv, tol = ctx.mpf(rho), ctx.mpf(tolerance)
    mismatch = _absolute_upper(1 - mass)
    if mismatch.b >= tol.a / 4:
        return {"accepted": False, "reason": "normalization exceeds tail budget",
                "mass_error_upper": _outward_float(mismatch)}
    exp_cut = ctx.exp(-80)

    def mixture(t):
        total = ctx.mpf(0)
        for w, r in zip(weights, rates):
            z = r * t
            total += w * (ctx.mpf([0, 1]) * exp_cut if z.a > 80 else ctx.exp(-z))
        return total

    def left_bound(z):
        t = ctx.exp(z)
        return mismatch + 2 * rho_iv * ctx.sqrt(t) / ctx.sqrt(ctx.pi) + t * rate_mean

    z_left, z_right = -8.0, 8.0
    for _ in range(160):
        left = left_bound(z_left)
        if left.b < tol.a / 4:
            break
        z_left -= 4.0
    else:
        raise ValueError("left-tail search exceeded its bounded profile")
    for _ in range(160):
        t = ctx.exp(z_right)
        reference_tail = 1 / (ctx.sqrt(ctx.pi) * rho_iv * ctx.sqrt(t))
        right = max(reference_tail.b, mixture(t).b)
        if right < tol.a / 4:
            break
        z_right += 4.0
    else:
        raise ValueError("right-tail search exceeded its bounded profile")
    # sup_{u>=0}|(u^2-u)e^-u| = (2+sqrt(5))*exp(-(3+sqrt(5))/2).
    curvature = (2 + ctx.sqrt(5)) * ctx.exp(-(3 + ctx.sqrt(5)) / 2) * (1 + mass)
    requested_step = math.sqrt(2 * tolerance / _outward_float(curvature))
    intervals = max(1, math.ceil((z_right - z_left) / requested_step))
    if intervals + 1 > max_points:
        raise ValueError("requested bound exceeds the interval evaluation budget")
    nodes = np.linspace(z_left, z_right, intervals + 1)
    maximum, max_width, max_gap, worst_z = ctx.mpf(0), 0.0, ctx.mpf(0), z_left
    for i, z in enumerate(nodes):
        t = ctx.exp(float(z))
        error = _erfcx_interval(ctx, rho_iv * ctx.sqrt(t)) - mixture(t)
        current = _absolute_upper(error)
        if current.b > maximum.b:
            maximum, worst_z = current, float(z)
        max_width = max(max_width, _outward_float(error.b - error.a))
        if i:
            gap = ctx.mpf(float(z)) - ctx.mpf(float(nodes[i - 1]))
            max_gap = max(max_gap, gap.b)
    interpolation = curvature * max_gap ** 2 / 8
    interior = maximum + interpolation
    overall = max(left.b, right, interior.b)
    bound = _outward_float(overall)
    return {"accepted": bound <= tolerance, "tolerance": tolerance,
            "uniform_error_upper": bound,
            "sampled_error_upper": _outward_float(maximum),
            "interpolation_error_upper": _outward_float(interpolation),
            "left_tail_upper": _outward_float(left),
            "right_tail_upper": _outward_float(right),
            "maximum_interval_width": max_width, "worst_log_time": worst_z,
            "log_time_interval": [z_left, z_right], "points": len(nodes),
            "maximum_log_time_gap": _outward_float(max_gap),
            "decimal_precision": decimal_precision,
            "scope": "exact real mixture of stored binary64 rates and weights",
            "evaluation_rounding_scope": "mpmath elementary interval operations"}
