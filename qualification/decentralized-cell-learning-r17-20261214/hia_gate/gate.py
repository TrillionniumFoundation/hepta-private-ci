"""Exact u64 two-norm gate; no floating arithmetic and no assertion-based rejection."""
from __future__ import annotations

U64_MAX = (1 << 64) - 1
M_CAP = 1 << 28

def _u64(x: int) -> int:
    if type(x) is not int or not 0 <= x <= U64_MAX:
        raise ValueError("not an unsigned 64-bit integer")
    return x

def _mul(a: int, b: int) -> int:
    return _u64(a * b)

def _sub(a: int, b: int) -> int:
    return _u64(a - b)

def _shl(a: int, count: int) -> int:
    if not 0 <= count < 64:
        raise ValueError("invalid shift count")
    # HIA checks the count only. This stronger simulation also checks that
    # no high bits would be discarded on any reached path.
    return _u64(a << count)

def _div(a: int, b: int) -> int:
    if b == 0:
        raise ValueError("division by zero")
    return _u64(a // b)

def gate_u64(m: int, h: int, ua_hi: int, ua_lo: int,
             ub_hi: int, ub_lo: int) -> bool:
    for x in (m, h, ua_hi, ua_lo, ub_hi, ub_lo):
        _u64(x)
    if not (1 <= m <= M_CAP and 1 <= h <= 128):
        return False
    if ua_hi != 0 or ub_hi != 0:
        return False
    if m == M_CAP:
        z_minus_1 = U64_MAX
    else:
        z_minus_1 = _sub(_shl(_mul(m, m), 8), 1)
    threshold = _div(z_minus_1, _mul(2, h))
    if ua_lo > threshold:
        return False
    return ub_lo <= _sub(threshold, ua_lo)

def oracle(m: int, h: int, ua_hi: int, ua_lo: int,
           ub_hi: int, ub_lo: int) -> bool:
    # Independent direct inequality. No threshold transformation is reused.
    for x in (m, h, ua_hi, ua_lo, ub_hi, ub_lo):
        if type(x) is not int or not 0 <= x < 2**64:
            raise ValueError("oracle argument is not u64")
    if m == 0 or m > 268435456 or h == 0 or h > 128:
        return False
    ua = ua_hi * 2**64 + ua_lo
    ub = ub_hi * 2**64 + ub_lo
    return 2 * h * (ua + ub) < 256 * m * m

def split_norm(u: int) -> tuple[int, int]:
    if type(u) is not int or not 0 <= u < 2**128:
        raise ValueError("not a u128 norm")
    return u >> 64, u & U64_MAX

