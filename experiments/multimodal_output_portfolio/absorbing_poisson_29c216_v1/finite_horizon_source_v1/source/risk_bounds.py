"""Strict saturation bounds. Imported functions are not executed at import.

The unchanged KL strict_exp is the sole transcendental backend.  Each sqrt,
each exp endpoint, and the entire risk call use the caller's durable trace.
No floating point, adaptive precision, or square-root library approximation.
"""
from fractions import Fraction as F
from math import isqrt
from vendor import kl_portfolio_once as strict


BITS = 192
SCALE = 1 << BITS
EXP_SOURCE_SHA256 = "89c0c229ce064242f06ff9100d3e4df8719c73ae4f058f51e3bbae6c5eed1344"


def _rational(x, name, bits):
    if type(x) is not F:
        raise TypeError(name + ": exact Fraction required")
    if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > bits:
        raise ValueError(name + ": fixed rational word gate")


def _out(lo, hi):
    if lo > hi:
        raise ValueError("Reversed bound")
    if lo == hi:
        return strict.Interval(lo, hi)
    left = (lo.numerator * SCALE) // lo.denominator
    right = -((-hi.numerator * SCALE) // hi.denominator)
    return strict.Interval(F(left, SCALE), F(right, SCALE))


def _meet(value, lo, hi):
    return strict.Interval(max(value.lo, lo), min(value.hi, hi))


def sqrt_dyadic(s):
    _rational(s, "sqrt energy", 4096)
    if not 0 <= s <= 1024:
        raise ValueError("Energy outside fixed [0,1024] exp-compatible domain")
    numerator_scaled = s.numerator * SCALE * SCALE
    integer_floor = numerator_scaled // s.denominator
    integer_root = isqrt(integer_floor)
    exact = integer_root * integer_root * s.denominator == numerator_scaled
    lo = F(integer_root, SCALE)
    hi = lo if exact else F(integer_root + 1, SCALE)
    return {"s": s, "bits": BITS, "integer_floor": integer_floor,
            "integer_root": integer_root, "exact": exact,
            "root": strict.Interval(lo, hi), "squared_endpoints": (lo * lo, hi * hi),
            "arithmetic": "isqrt(floor(s*2^384)); no adaptive precision"}


def risk(s, scale, trace):
    """Return true g=-A*tanh(sqrt(s))^2 and g' enclosures.

    The outer caller must retain this complete return before checking it.
    Child mathematical boundaries retain their original values separately.
    """
    _rational(s, "risk energy", 4096)
    _rational(scale, "risk scale", 256)
    if not 0 <= s <= 1024 or not 0 <= scale <= 1:
        raise ValueError("Fixed risk domain s in [0,1024], A in [0,1]")
    common = {"energy": s, "scale": scale, "bits": BITS,
              "exp_source_sha256": EXP_SOURCE_SHA256,
              "function": "g(s)=-A*tanh(sqrt(s))^2"}
    if scale == 0:
        return dict(common, branch="analytic_zero_scale", g=strict.Interval(F(0), F(0)),
                    gp=strict.Interval(F(0), F(0)), sqrt=None, exp_endpoints=(),
                    exact_for_all_energies_when_scale_zero=True)
    if s == 0:
        return dict(common, branch="analytic_zero_energy", g=strict.Interval(F(0), F(0)),
                    gp=strict.Interval(-scale, -scale), sqrt=None, exp_endpoints=(),
                    gpp_at_zero=F(4, 3) * scale)
    sq = trace.call("sqrt", lambda: sqrt_dyadic(s), {"s": s, "bits": BITS})
    sq_pin = dict(trace.last_return)
    x = sq["root"]
    if x.lo <= 0:
        raise ValueError("Nonzero energy has zero lower sqrt bound; fixed precision rejects")
    if 2 * x.hi > 64:
        raise ValueError("Exp endpoint exceeds unchanged strict_exp domain")
    # Both endpoint calls are retained even when the dyadic sqrt is exact.
    e_lo = trace.call("exp", lambda: strict.strict_exp(2 * x.lo), {"x": 2 * x.lo})
    e_lo_pin = dict(trace.last_return)
    e_hi = trace.call("exp", lambda: strict.strict_exp(2 * x.hi), {"x": 2 * x.hi})
    e_hi_pin = dict(trace.last_return)
    exponential = strict.Interval(e_lo.lo, e_hi.hi)
    if exponential.lo < 1:
        raise ArithmeticError("Positive exponential lower endpoint below one")
    t = _meet(_out((exponential.lo - 1) / (exponential.lo + 1),
                    (exponential.hi - 1) / (exponential.hi + 1)), F(0), F(1))
    c = _meet(_out(1 - t.hi * t.hi, 1 - t.lo * t.lo), F(0), F(1))
    product = _out(t.lo * c.lo, t.hi * c.hi)
    phi_prime = _out(product.lo / x.hi, product.hi / x.lo)
    phi_prime = _meet(phi_prime, F(0), F(1))
    g_raw = _out(-scale * t.hi * t.hi, -scale * t.lo * t.lo)
    gp_raw = _out(-scale * phi_prime.hi, -scale * phi_prime.lo)
    phi_lower = max(F(0), s - F(2, 3) * s * s)
    phi_upper = min(s, F(1))
    g = _meet(g_raw, -scale * phi_upper, -scale * phi_lower)
    gp = _meet(gp_raw, -scale, min(F(0), -scale + F(4, 3) * scale * s))
    return dict(common, branch="positive_energy", sqrt=sq, sqrt_return=sq_pin,
                exp_endpoints=({"argument": 2 * x.lo, "returned": e_lo, "receipt": e_lo_pin},
                               {"argument": 2 * x.hi, "returned": e_hi, "receipt": e_hi_pin}),
                exponential=exponential, tanh=t, sech_squared=c,
                product=product, phi_prime=phi_prime, g_raw=g_raw, gp_raw=gp_raw,
                g=g, gp=gp,
                analytic_intersections={"g": (-scale * phi_upper, -scale * phi_lower),
                                        "gp": (-scale, min(F(0), -scale + F(4, 3) * scale * s))})
