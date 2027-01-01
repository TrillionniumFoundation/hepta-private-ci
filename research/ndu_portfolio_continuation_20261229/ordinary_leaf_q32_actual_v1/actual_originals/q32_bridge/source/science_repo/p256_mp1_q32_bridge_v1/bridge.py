"""Exact outward P256 action enclosures for the existing MP1 Q32 constructor.

The source scope is retained, not interpreted or authenticated. No Rust owner,
NDU evaluator, model, filesystem, or execution acknowledgement is invoked.
"""
from dataclasses import dataclass

from categorical256_ndu_interval_v1 import interval_fixed as f
from fixed_law_multimodal_optimizer_v2.control import Work

_SHIFT = 1 << 224
_MINIMUM = -(9 << 256)
_SCOPE_BYTES = 4096


@dataclass(frozen=True)
class ConvertedCatalog:
    """Complete five-slot constructor arguments; Rust validation remains required."""

    source_scope: bytes
    source_intervals: tuple
    raw_bounds: tuple


def convert_catalog(intervals, *, source_scope, work):
    """Retain Emit/Text/Audio/Image/Video slots and charge the caller's existing Work.

    Legal-action completeness and the meaning of the retained scope are external
    obligations. None is preserved; it is never converted into a zero value.
    """
    raw = []
    try:
        if type(work) is not Work:
            raise TypeError("the original shared Work type is required")
        work.take("mp1_q32_catalog")
        if (type(f.BITS) is not int or f.BITS != 256
                or type(f.SCALE) is not int or f.SCALE != 1 << 256):
            raise ValueError("the original P256 grid is required")
        if type(source_scope) is not bytes or not 1 <= len(source_scope) <= _SCOPE_BYTES:
            raise ValueError("bounded immutable original scope bytes required")
        if type(intervals) is not tuple or len(intervals) != 5:
            raise ValueError("exactly five immutable MP1 action slots required")
        if all(value is None for value in intervals):
            raise ValueError("at least one action enclosure required")
        for value in intervals:
            work.take("mp1_q32_slot")
            if value is None:
                raw.append(None)
                continue
            if type(value) is not f.Interval:
                raise TypeError("the original P256 Interval type is required")
            lo, hi = f.integer(value.lo), f.integer(value.hi)
            if not _MINIMUM <= lo <= hi <= 0:
                raise ValueError("ordered P256 action enclosure in [-9,0] required")
            work.take("mp1_q32_endpoints", 2)
            raw.append((lo // _SHIFT, f.ceildiv(hi, _SHIFT)))
        result = ConvertedCatalog(source_scope, intervals, tuple(raw))
        work.check()
        return result
    except BaseException as primary:
        try:
            primary.mp1_q32_input = (intervals, source_scope)
            primary.mp1_q32_partial = tuple(raw)
            primary.mp1_q32_work = work
        except BaseException:
            pass
        raise
