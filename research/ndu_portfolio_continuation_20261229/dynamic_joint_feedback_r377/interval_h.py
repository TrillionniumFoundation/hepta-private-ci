"""Rigorous rational H inverse for the declared |u|<=8 reference domain.
SOURCE_ONLY. No float/libm, model, risk evaluation, or process side effects.
"""
from dataclasses import dataclass
from fractions import Fraction as Q

MAX_ARGUMENT = Q(8)
MAX_BITS = 32768
MAX_SERIES = 128
MAX_RANGE_HALVINGS = 32
MAX_INVERSE_STEPS = 96

def checked(value):
    value = Q(value)
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > MAX_BITS:
        raise ValueError("H rational bit cap exceeded")
    return value

def exact(value):
    if type(value) not in (int, Q):
        raise TypeError("H inputs require exact int/Fraction")
    return checked(value)

@dataclass
class HWork:
    inverse_started: int = 0
    inverse_completed: int = 0
    inverse_steps: int = 0
    point_enclosures: int = 0
    cosh_terms: int = 0
    log_terms: int = 0
    range_halvings: int = 0
    phase: str = "NOT_STARTED"

def _cosh(x, tolerance, work):
    x = abs(checked(x))
    if x > MAX_ARGUMENT or tolerance <= 0:
        raise ValueError("cosh domain/tolerance")
    if x == 0:
        return Q(1), Q(1)
    xx, total, term = checked(x*x), Q(1), Q(1)
    for n in range(MAX_SERIES):
        following = checked(term*xx / ((2*n+1)*(2*n+2)))
        ratio = checked(xx / ((2*n+3)*(2*n+4)))
        if ratio < 1:
            tail = checked(following/(1-ratio))
            if tail <= tolerance:
                return total, checked(total+tail)
        total, term = checked(total+following), following
        work.cosh_terms += 1
    raise ArithmeticError("fixed cosh series budget exhausted")

def _log_unit(y, tolerance, work):
    if not 1 <= y <= 2 or tolerance <= 0:
        raise ValueError("log unit domain/tolerance")
    if y == 1:
        return Q(0), Q(0)
    t = checked((y-1)/(y+1))
    tt, power, total = checked(t*t), t, Q(0)
    for n in range(MAX_SERIES):
        total = checked(total+power/(2*n+1))
        power = checked(power*tt)
        work.log_terms += 1
        tail = checked(2*power/((2*n+3)*(1-tt)))
        if tail <= tolerance:
            lo = checked(2*total)
            return lo, checked(lo+tail)
    raise ArithmeticError("fixed logarithm series budget exhausted")

def _log_ge_one(y, tolerance, work):
    if y < 1 or tolerance <= 0:
        raise ValueError("log domain/tolerance")
    reduced, shifts = y, 0
    while reduced >= 2:
        if shifts >= MAX_RANGE_HALVINGS:
            raise ArithmeticError("fixed logarithm range budget exhausted")
        reduced = checked(reduced/2)
        shifts += 1
        work.range_halvings += 1
    share = checked(tolerance/(shifts+1))
    lo, hi = _log_unit(reduced, share, work)
    if shifts:
        two_lo, two_hi = _log_unit(Q(2), share, work)
        lo = checked(lo+shifts*two_lo)
        hi = checked(hi+shifts*two_hi)
    return lo, hi

def logcosh_interval(x, tolerance, work):
    x, tolerance = exact(x), exact(tolerance)
    if abs(x) > MAX_ARGUMENT or tolerance <= 0:
        raise ValueError("logcosh domain/tolerance")
    work.phase = "LOGCOSH"
    if x == 0:
        return Q(0), Q(0)
    share = checked(min(tolerance, Q(1))/4)
    c_lo, c_hi = _cosh(x, share, work)
    l_lo, _ = _log_ge_one(c_lo, share, work)
    _, l_hi = _log_ge_one(c_hi, share, work)
    lo, hi = max(Q(0), l_lo), min(abs(x), l_hi)
    if lo > hi or hi-lo > tolerance:
        raise ArithmeticError("invalid logcosh enclosure")
    return lo, hi

def h_interval(x, delta, rho, lam, tolerance, work):
    x, delta, rho, lam, tolerance = map(exact, (x, delta, rho, lam, tolerance))
    a, b = checked(1+delta*rho), checked(delta*lam)
    m = checked(a-b)
    if delta <= 0 or lam < 0 or m <= 0 or tolerance <= 0 or abs(x) > MAX_ARGUMENT:
        raise ValueError("H profile/domain/tolerance")
    work.point_enclosures += 1
    work.phase = "H_POINT"
    if b == 0 or x == 0:
        value = checked(a*x)
        return value, value
    lo, hi = logcosh_interval(x, checked(tolerance/b), work)
    return checked(a*x+b*lo), checked(a*x+b*hi)

def inverse_h(rhs, delta, rho, lam, tolerance, work):
    """Enclose all H^{-1}(r), r in the supplied nonpositive interval.
    Tolerance is excess width beyond (rhs_hi-rhs_lo)/min H'.
    Exhaustion raises; it never labels an unresolved interval as converged.
    """
    if not isinstance(work, HWork):
        raise TypeError("explicit shared HWork required")
    if not isinstance(rhs, tuple) or len(rhs) != 2:
        raise ValueError("rhs must be a rational interval")
    rlo, rhi = map(exact, rhs)
    delta, rho, lam, tolerance = map(exact, (delta, rho, lam, tolerance))
    a, b = checked(1+delta*rho), checked(delta*lam)
    m = checked(a-b)
    if rlo > rhi or rhi > 0 or delta <= 0 or lam < 0 or m <= 0:
        raise ValueError("nonpositive H inverse/profile contract")
    if not Q(1, 1 << 128) <= tolerance <= 1:
        raise ValueError("H inverse tolerance range")
    work.inverse_started += 1
    work.phase = "INVERSE_H"
    if b == 0:
        lo, hi = checked(rlo/a), checked(rhi/a)
        if max(abs(lo), abs(hi)) > MAX_ARGUMENT:
            raise ValueError("H inverse outside declared domain")
        work.inverse_completed += 1
        work.phase = "COMPLETE"
        return (lo, hi), {"steps": 0, "linear": True, "excess_tolerance": tolerance}
    lo, hi = checked(rlo/m), checked(rhi/a)
    if lo > hi or max(abs(lo), abs(hi)) > MAX_ARGUMENT:
        raise ValueError("H inverse outside declared domain")
    target = checked((rhi-rlo)/m+tolerance)
    point_tolerance = checked(m*tolerance/4)
    steps = 0
    while hi-lo > target:
        if steps >= MAX_INVERSE_STEPS:
            raise ArithmeticError("fixed H inverse step budget exhausted")
        mid = checked((lo+hi)/2)
        hlo, hhi = h_interval(mid, delta, rho, lam, point_tolerance, work)
        steps += 1
        work.inverse_steps += 1
        if hhi < rlo:
            lo = mid
        elif hlo > rhi:
            hi = mid
        else:
            lo = max(lo, checked(mid-max(Q(0), hhi-rlo)/m))
            hi = min(hi, checked(mid+max(Q(0), rhi-hlo)/m))
        if lo > hi:
            raise ArithmeticError("H inverse interval became empty")
    work.inverse_completed += 1
    work.phase = "COMPLETE"
    return (lo, hi), {"steps": steps, "linear": False, "excess_tolerance": tolerance}

def dyadic_outer(interval, bits):
    if type(bits) is not int or not 1 <= bits <= 128:
        raise ValueError("dyadic precision range")
    lo, hi = map(exact, interval)
    if lo > hi:
        raise ValueError("empty interval")
    scale = 1 << bits
    lower = (lo.numerator*scale)//lo.denominator
    upper = -((-hi.numerator*scale)//hi.denominator)
    return Q(lower, scale), Q(upper, scale)
