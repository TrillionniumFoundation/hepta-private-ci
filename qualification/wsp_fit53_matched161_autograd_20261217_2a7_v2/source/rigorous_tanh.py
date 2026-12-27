#!/usr/bin/env python3
"""Strict rational enclosures for tanh(z/2), without transcendental float calls.

All integers/Fractions in certificates denote exact real coefficients.  The
caller must separately validate any binary64 Actor implementation.
"""
from fractions import Fraction as F

INTERNAL_BITS = 128
OUTPUT_BITS = 96
HIGHEST_TAYLOR_DEGREE = 32
MAX_ABS_CENTER = F(64)
CURVATURE_REMAINDER = F(1, 10)

def ceildiv(a, b):
    if b <= 0:
        raise ValueError("positive denominator required")
    return -((-a) // b)

def floor_scaled(x, bits):
    x = F(x)
    return (x.numerator << bits) // x.denominator

def ceil_scaled(x, bits):
    x = F(x)
    return ceildiv(x.numerator << bits, x.denominator)

def outward(xlo, xhi, bits=OUTPUT_BITS):
    xlo, xhi = F(xlo), F(xhi)
    if xlo > xhi:
        raise ValueError("reversed interval")
    den = 1 << bits
    return F(floor_scaled(xlo, bits), den), F(ceil_scaled(xhi, bits), den)

def exp_nonnegative_interval(x, bits=INTERNAL_BITS,
                             degree=HIGHEST_TAYLOR_DEGREE):
    """Return exact endpoints containing exp(x), for 0<=x<=64.

    Reduce x by 2**k until y<=1/8.  Terms 0,...,degree are included.
    At integer scale S, every multiplication/division is rounded outwards.
    The omitted tail starts at degree+1.  Successive tail ratios are at
    most y/(degree+2), so next_term/(1-y/(degree+2)) is an upper bound.
    Repeated positive squaring preserves interval inclusion.
    """
    x = F(x)
    if not F(0) <= x <= MAX_ABS_CENTER:
        raise ValueError("center outside predeclared exact interval domain")
    if bits < 32 or degree < 1:
        raise ValueError("unsupported proof parameters")
    k = 0
    y = x
    while y > F(1, 8):
        y /= 2
        k += 1
    scale = 1 << bits
    yl = floor_scaled(y, bits)
    yu = ceil_scaled(y, bits)
    assert 0 <= yl <= yu <= scale // 8
    term_l = term_u = scale
    sum_l = sum_u = scale
    for j in range(1, degree + 1):
        term_l = term_l * yl // (scale * j)
        term_u = ceildiv(term_u * yu, scale * j)
        sum_l += term_l
        sum_u += term_u
    next_u = ceildiv(term_u * yu, scale * (degree + 1))
    tail_u = ceildiv(next_u * scale * (degree + 2),
                     scale * (degree + 2) - yu)
    lo, hi = sum_l, sum_u + tail_u
    for _ in range(k):
        lo = lo * lo // scale
        hi = ceildiv(hi * hi, scale)
    assert scale <= lo <= hi
    return F(lo, scale), F(hi, scale)

def tangent_interval(z):
    """Return t(z), t'(z), and midpoint error bounds as exact Fractions."""
    z = F(z)
    if abs(z) > MAX_ABS_CENTER:
        raise ValueError("abs(z)>64")
    if z == 0:
        tl = tu = F(0)
        gl = gu = F(1, 2)
    else:
        el, eu = exp_nonnegative_interval(abs(z))
        pl = (el - 1) / (el + 1)
        pu = (eu - 1) / (eu + 1)
        tl, tu = (pl, pu) if z > 0 else (-pu, -pl)
        tl, tu = outward(tl, tu)
        largest_square = max(tl * tl, tu * tu)
        smallest_square = F(0) if tl <= 0 <= tu else min(tl * tl, tu * tu)
        gl, gu = outward((1 - largest_square) / 2,
                           (1 - smallest_square) / 2)
    assert -1 <= tl <= tu <= 1
    assert 0 <= gl <= gu <= F(1, 2)
    return {
        "z0": z, "t_lo": tl, "t_hi": tu,
        "g_lo": gl, "g_hi": gu,
        "t_mid": (tl + tu) / 2,
        "g_mid": (gl + gu) / 2,
        "eps0": (tu - tl) / 2,
        "eps1": (gu - gl) / 2,
    }

def lower_terminal_difference(beta_difference, d, interval, rho=F(1)):
    """Lower bound beta*(t(z0+d)), valid only for |d|<=rho."""
    beta = int(beta_difference)
    if beta not in (-2, -1, 0, 1, 2):
        raise ValueError("not a six-action beta difference")
    d, rho = F(d), F(rho)
    if rho < 0 or abs(d) > rho:
        raise ValueError("outside frozen trust region")
    if abs(interval["z0"]) + rho >= 700:
        raise ValueError("clipped sigmoid region excluded")
    e = interval["eps0"] + rho * interval["eps1"]
    e += CURVATURE_REMAINDER * d * d
    return beta * (interval["t_mid"] + interval["g_mid"] * d) - abs(beta) * e

def encode_interval(i):
    return {k: str(v) for k, v in i.items()}

def decode_interval(i):
    return {k: F(v) for k, v in i.items()}
