"""Rational, time-uniform lower bound for randomly assigned complete episodes."""
from fractions import Fraction as F
from functools import lru_cache

LAMBDAS = tuple(F(1, 2**j) for j in range(1, 11))


def _log_part(x, terms=48):
    """For 1 <= x <= 2, bound ln x by a positive rational series."""
    if not F(1) <= x <= F(2):
        raise ValueError("log argument outside reduced interval")
    z = (x-1) / (x+1)
    z2 = z*z
    power, lower = z, F(0)
    for k in range(terms):
        lower += 2*power / (2*k+1)
        power *= z2
    upper = lower + 2*power / ((2*terms+1)*(1-z2))
    return lower, upper


@lru_cache(maxsize=256)
def log_interval(x):
    x = F(x)
    if x < 1:
        raise ValueError("log bound expects x >= 1")
    exponent = 0
    while x > 2:
        exponent += 1
        x /= 2
    a, b = _log_part(x)
    c, d = _log_part(F(2))
    return a + exponent*c, b + exponent*d


def alpha_for(total, generation, strata):
    """Sum over all generations and strata never exceeds total."""
    if not 0 < total < 1 or type(generation) is not int or generation < 1:
        raise ValueError("invalid confidence allocation")
    if type(strata) is not int or strata < 1:
        raise ValueError("invalid stratum count")
    return F(total, generation*(generation+1)*strata)


@lru_cache(maxsize=256)
def constants(alpha):
    if not 0 < alpha < 1:
        raise ValueError("alpha must be strictly between zero and one")
    # Both families share equal portions of the same alpha budget.
    return log_interval(F(STREAMS, alpha))[1]


def radius(n, width, alpha):
    if type(n) is not int or n < 0 or width <= 0:
        raise ValueError("invalid count or utility interval")
    ell = constants(F(alpha))
    # Lambda is applied to the estimator divided by width.
    return F(width) * min(ell/lam + lam*n/2 for lam in LAMBDAS)


def lower_gain(n, observed_sum, width, alpha):
    """Bounds cumulative conditional mean child-minus-parent utility."""
    return F(observed_sum) - radius(n, width, alpha)


def centered(arm, utility, low, high):
    if type(arm) is not int or arm not in (0, 1):
        raise ValueError("a fair coin outcome is required")
    if not low <= utility <= high or not low < high:
        raise ValueError("utility outside its predeclared interval")
    return (2*arm-1) * (2*F(utility)-low-high)


VAR_LAMBDAS = (F(1, 16), F(1, 8), F(1, 4), F(1, 2), F(3, 4),
               F(7, 8), F(15, 16), F(31, 32), F(63, 64), F(127, 128))
STREAMS = len(LAMBDAS)+len(VAR_LAMBDAS)


@lru_cache(maxsize=32)
def psi(lam):
    """Upper bound for -ln(1-lambda)-lambda, with lambda in (0,1)."""
    if not 0 < lam < 1:
        raise ValueError("variance parameter must be in (0,1)")
    return log_interval(1/(1-lam))[1]-lam


@lru_cache(maxsize=512)
def variance_parameters(scale, alpha):
    if scale <= 0:
        raise ValueError("positive residual bound required")
    ell = constants(F(alpha))
    return tuple((psi(lam)/(lam*scale), scale*ell/lam) for lam in VAR_LAMBDAS)


def variance_gain(known_sum, residual_squares, pending_ranges, prediction, scale, alpha):
    """Missing terms minimize a concave quadratic over the chosen arm's range."""
    best = None
    for coefficient, intercept in variance_parameters(F(scale), F(alpha)):
        score = F(known_sum)-coefficient*residual_squares-intercept
        for entry in pending_ranges:
            count, low, high = entry[:3]
            forecast = entry[3] if len(entry) == 4 else prediction
            worst = min(v-coefficient*(v-forecast)**2 for v in (low, high))
            score += count*worst
        best = score if best is None else max(best, score)
    return best
