"""Integer-domain admission with a same-coefficient finite-horizon bound.

Only host coefficient admission changes. Core, ABI, ELF, and four HIA claims
are the frozen quotient-witness primitive. The bound compares trajectories
using the same actual f32 coefficient sequence, interpreted as exact rationals;
it is not a full-network theorem when later-layer coefficients diverge.
"""
from fractions import Fraction

from .driver import SCALE, DomainError, unit_fraction, validate_row


def quantize_coefficients(values):
    if len(values) != 5:
        raise DomainError("db,g,rb,da,ra required")
    exact = tuple(unit_fraction(value) for value in values)
    words = tuple(value.numerator * SCALE // value.denominator for value in exact)
    validate_row((0, 0, *words[:3]))
    validate_row((0, 0, words[3], 0, words[4]))
    return words


def advance_error_bound(coefficients, previous):
    """Same-coefficient componentwise bound; no contraction assumption."""
    db, coupling, unused_rb, da, unused_ra = map(Fraction, coefficients)
    boundary_error, ready_error = previous
    return (db * boundary_error + coupling * ready_error + Fraction(4, SCALE),
            da * ready_error + Fraction(3, SCALE))
