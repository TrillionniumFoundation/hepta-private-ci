"""Exact two-outcome retention guard on the positive binary64 storage grid.

Choose the farthest feasible stored point on the parent-to-proposal segment.
Both p and the actual binary64 subtraction 1.0-p preserve 1999/2000 of the
parent's corresponding scalar. No logarithm, label, model call, randomness or
unbounded nextafter loop enters the selection. Mathematical np.log1p-style
loss bounds additionally account for complement rounding, as in the proof.
"""
from fractions import Fraction
import math
import struct
import sys


RETENTION_FACTOR = Fraction(1999, 2000)
REAL_SCORING_LOSS_UPPER = Fraction(1, 1999)
BINARY64_UNIT_ROUNDOFF = Fraction(1, 2**53)
MAX_BINARY_SEARCH_STEPS = 62


def _validate_probability(value, name):
    if type(value) is not float or not math.isfinite(value) or not 0.0 < value < 1.0:
        raise ValueError(name+" must be an interior finite Python binary64 float")
    if (sys.float_info.radix, sys.float_info.mant_dig, sys.float_info.max_exp,
            struct.calcsize("d")) != (2, 53, 1024, 8):
        raise RuntimeError("IEEE binary64 storage is required")


def _bits(value):
    return struct.unpack("<Q", struct.pack("<d", value))[0]


def _value(bits):
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def _feasible(value, lower_plus, lower_minus):
    return (Fraction.from_float(value) >= lower_plus
            and Fraction.from_float(1.0-value) >= lower_minus)


def _solve(parent_p, proposal_p):
    _validate_probability(parent_p, "parent_p")
    _validate_probability(proposal_p, "proposal_p")
    lower_plus = RETENTION_FACTOR*Fraction.from_float(parent_p)
    lower_minus = RETENTION_FACTOR*Fraction.from_float(1.0-parent_p)
    parent_bits, proposal_bits = _bits(parent_p), _bits(proposal_p)
    steps = 0
    if parent_bits <= proposal_bits:
        left, right = parent_bits, proposal_bits
        while left < right:
            middle = (left+right+1)//2
            if _feasible(_value(middle), lower_plus, lower_minus):
                left = middle
            else:
                right = middle-1
            steps += 1
            if steps > MAX_BINARY_SEARCH_STEPS:
                raise ArithmeticError("binary64 search exceeded its finite grid bound")
    else:
        left, right = proposal_bits, parent_bits
        while left < right:
            middle = (left+right)//2
            if _feasible(_value(middle), lower_plus, lower_minus):
                right = middle
            else:
                left = middle+1
            steps += 1
            if steps > MAX_BINARY_SEARCH_STEPS:
                raise ArithmeticError("binary64 search exceeded its finite grid bound")
    selected = _value(left)
    if not _feasible(selected, lower_plus, lower_minus):
        raise ArithmeticError("selected storage point violates the exact scalar contract")
    return selected, steps


def safe_binary_blend(parent_p, proposal_p):
    """Return the farthest feasible binary64 probability toward the proposal.

The exact Fraction comparisons refer to actual output scalars. The associated
real-log bound for clipped log/log1p scores includes complement rounding;
NumPy/libm and aggregation errors are separate, not universally bounded here.
"""
    return _solve(parent_p, proposal_p)[0]


def ratio_audit(parent_p, proposal_p):
    """Report exact scalar ratios and the next-point maximality check."""
    selected, steps = _solve(parent_p, proposal_p)
    selected_bits, proposal_bits = _bits(selected), _bits(proposal_p)
    plus_ratio = Fraction.from_float(selected)/Fraction.from_float(parent_p)
    minus_ratio = Fraction.from_float(1.0-selected)/Fraction.from_float(1.0-parent_p)
    next_bits, next_feasible = None, None
    if selected_bits != proposal_bits:
        next_bits = selected_bits+(1 if proposal_bits > selected_bits else -1)
        next_feasible = _feasible(_value(next_bits),
                                  RETENTION_FACTOR*Fraction.from_float(parent_p),
                                  RETENTION_FACTOR*Fraction.from_float(1.0-parent_p))
        if next_feasible:
            raise ArithmeticError("the selected point is not farthest on the stored segment")
    return {"schema": "hepta.binary64.safe-probability-blend.v1",
            "parent_probability_plus": parent_p, "parent_probability_minus": 1.0-parent_p,
            "proposal_probability_plus": proposal_p,
            "probability_plus": selected, "probability_minus": 1.0-selected,
            "parent_bits": _bits(parent_p), "proposal_bits": proposal_bits,
            "selected_bits": selected_bits, "binary_search_steps": steps,
            "retention_factor_exact": str(RETENTION_FACTOR),
            "plus_ratio_exact": str(plus_ratio), "minus_ratio_exact": str(minus_ratio),
            "real_log_log1p_scoring_upper_exact": str(REAL_SCORING_LOSS_UPPER),
            "next_bits_toward_proposal": next_bits, "next_point_feasible": next_feasible,
            "libm_error_bound_claimed": False, "quality_adoption_claimed": False}
