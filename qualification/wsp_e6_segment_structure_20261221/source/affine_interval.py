"""Exact intersection of original affine nonnegative predicates on [0,1]."""
from fractions import Fraction as F


def intersect_closed(rows):
    lower, upper = F(0), F(1)
    lower_rows, upper_rows, constant_failures = [], [], []
    for identity, left, right in rows:
        left, right = F(left), F(right)
        slope = right-left
        if not slope:
            if left < 0:
                constant_failures.append(identity)
            continue
        boundary = -left/slope
        if slope > 0:
            if boundary > lower:
                lower, lower_rows = boundary, [identity]
            elif boundary == lower:
                lower_rows.append(identity)
        else:
            if boundary < upper:
                upper, upper_rows = boundary, [identity]
            elif boundary == upper:
                upper_rows.append(identity)
    return dict(nonempty=not constant_failures and lower <= upper,
                lower_exact=str(lower), upper_exact=str(upper),
                lower_closed=True, upper_closed=True,
                lower_active_rows=lower_rows, upper_active_rows=upper_rows,
                constant_failure_rows=constant_failures)
