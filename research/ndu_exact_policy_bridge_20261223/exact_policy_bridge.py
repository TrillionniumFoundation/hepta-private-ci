"""Exact same-floor policy bridge using integer arithmetic only.

The caller supplies independent uniform tickets; this module contains no RNG.
Input: five positive little-endian F32 weight words in [2**-16, 1].
Both interfaces realize r_i = 1/16 + (11/16) p_i after exact normalization.
This is a Python reference for a bounded integer ABI, not a verified HIA kernel.
"""
from __future__ import annotations
import struct
from math import gcd

MIN_WORD = 0x37800000
MAX_WORD = 0x3F800000
SCALE = 1 << 39
HIA_U32_MAX_DENOMINATOR = (1 << 32) - 16

def _parts(raw: bytes) -> tuple[tuple[int, ...], int]:
    if type(raw) is not bytes or len(raw) != 20:
        raise ValueError("five little-endian F32 words required")
    words = struct.unpack("<5I", raw)
    if any(w < MIN_WORD or w > MAX_WORD for w in words):
        raise ValueError("F32 weights outside positive [2^-16,1] profile")
    numerators = tuple(((1 << 23) | (w & 0x7FFFFF)) << ((w >> 23) - 111) for w in words)
    total = sum(numerators)
    if not all((1 << 23) <= n <= SCALE for n in numerators) or not 0 < total <= 5 * SCALE:
        raise ArithmeticError("admitted integer range")
    return numerators, total

def _ticket(value: int, bound: int, name: str) -> None:
    if type(value) is not int or not 0 <= value < bound:
        raise ValueError(name + " outside half-open integer interval")

def exact_law(raw: bytes) -> tuple[tuple[int, ...], int]:
    """Return positive integer action masses and their common denominator."""
    ns, total = _parts(raw)
    masses = tuple(total + 11 * n for n in ns)
    denominator = 16 * total
    if sum(masses) != denominator or denominator >= (1 << 46):
        raise ArithmeticError("exact law range or normalization")
    return masses, denominator


def hia_u32_law(raw: bytes) -> tuple[tuple[int, ...], int]:
    """Exact same-floor masses for the existing u32 HIA ABI, or explicit rejection.

    Reducing input weights and then gcd(S, all masses) preserves the multiple-of-16
    contract and gives its smallest exact denominator. No fallback rounding or truncation is performed on capacity failure.
    """
    ns, total = _parts(raw)
    divisor = gcd(*ns)
    reduced = tuple(n // divisor for n in ns)
    total //= divisor
    masses = tuple(total + 11 * n for n in reduced)
    preserving_divisor = gcd(total, *masses)
    masses = tuple(n // preserving_divisor for n in masses)
    total //= preserving_divisor
    denominator = 16 * total
    if not 16 <= denominator <= HIA_U32_MAX_DENOMINATOR:
        raise ValueError("exact normalized law exceeds existing HIA u32 denominator profile")
    if denominator % 16 or sum(masses) != denominator or any(
            not total <= n <= 3 * denominator // 4 for n in masses):
        raise ArithmeticError("existing HIA positive-floor profile")
    return masses, denominator

def _counts(ns: tuple[int, ...], total: int, ticket: int) -> tuple[int, ...]:
    _ticket(ticket, total, "rounding ticket")
    previous = 0
    counts = []
    for n in ns:
        whole, remainder = divmod(11 * n, total)
        current = previous + remainder
        increment = (current + ticket) // total - (previous + ticket) // total
        if increment not in (0, 1):
            raise ArithmeticError("non-binary dependent rounding")
        counts.append(1 + whole + increment)
        previous = current
    if previous % total or not 0 <= previous // total <= 4:
        raise ArithmeticError("residual total is not integral")
    if min(counts) < 1 or max(counts) > 12 or sum(counts) != 16:
        raise ArithmeticError("count16 invariant")
    return tuple(counts)

def count16(raw: bytes, rounding_ticket: int) -> tuple[int, ...]:
    """Deterministic counts for an external uniform ticket in [0,S)."""
    ns, total = _parts(raw)
    return _counts(ns, total, rounding_ticket)

def _pick(masses: tuple[int, ...], denominator: int, ticket: int) -> int:
    _ticket(ticket, denominator, "action ticket")
    prefix = 0
    for i, n in enumerate(masses):
        prefix += n
        if ticket < prefix:
            return i
    raise ArithmeticError("missing action")

def count16_action(raw: bytes, rounding_ticket: int, action_ticket: int) -> tuple[tuple[int, ...], int]:
    """For independent uniform u in [0,S), v in [0,16), return counts and action."""
    ns, total = _parts(raw)
    counts = _counts(ns, total, rounding_ticket)
    return counts, _pick(counts, 16, action_ticket)

def direct_action(raw: bytes, ticket: int) -> int:
    """One independent uniform ticket in [0,16S) realizes the same action law."""
    masses, denominator = exact_law(raw)
    return _pick(masses, denominator, ticket)

def mixture_intervals(raw: bytes) -> tuple[int, tuple[tuple[int, int, tuple[int, ...]], ...]]:
    """Return all <=5 constant-count intervals of integer tickets, without RNG.

    Each (lo, hi, counts) has exact probability (hi-lo)/S.
    This enumerable representation is for verification, not a new actor feature.
    """
    ns, total = _parts(raw)
    points = {0, total}
    prefix = 0
    for n in ns:
        prefix += (11 * n) % total
        points.add((-prefix) % total)
    ordered = sorted(points)
    intervals = tuple((lo, hi, _counts(ns, total, lo)) for lo, hi in zip(ordered, ordered[1:]) if lo < hi)
    if not 1 <= len(intervals) <= 5:
        raise ArithmeticError("mixture interval bound")
    marginal_numerators = tuple(sum((hi-lo) * counts[i] for lo, hi, counts in intervals) for i in range(5))
    if marginal_numerators != tuple(total + 11 * n for n in ns):
        raise ArithmeticError("mean-preserving identity")
    return total, intervals
