"""Generic exact formula; no retained observations, file I/O, or optimizer."""
from fractions import Fraction


def residual_corrected_bound(rows, multipliers, dimension, box_radius, l1_radius):
    """Return a lower bound for x=(d,t), c=(0,1), Ax<=b and stated domains.

    Each row is (sparse coefficient dict, exact RHS). All values must already be
    Fractions. This function does not establish the origin of those inputs or
    primal feasibility of any separately supplied candidate.
    """
    if not isinstance(dimension, int) or dimension < 1:
        raise ValueError('positive increment dimension required')
    if not isinstance(box_radius, Fraction) or not isinstance(l1_radius, Fraction):
        raise TypeError('exact rational radii required')
    if box_radius < 0 or l1_radius < 0 or len(rows) != len(multipliers):
        raise ValueError('invalid domain or row count')
    transpose = [Fraction() for _ in range(2 * dimension)]
    rhs_term = Fraction()
    for (coefficients, rhs), multiplier in zip(rows, multipliers, strict=True):
        if not isinstance(rhs, Fraction) or not isinstance(multiplier, Fraction):
            raise TypeError('exact rational row and multiplier required')
        if multiplier > 0:
            raise ValueError('nonpositive multiplier required')
        rhs_term += multiplier * rhs
        for column, coefficient in coefficients.items():
            if not isinstance(column, int) or not 0 <= column < 2 * dimension:
                raise ValueError('column outside declared domain')
            if not isinstance(coefficient, Fraction):
                raise TypeError('exact rational coefficient required')
            transpose[column] += multiplier * coefficient
    residual = [Fraction(int(j >= dimension)) - value for j, value in enumerate(transpose)]
    box_term = -box_radius * sum(map(abs, residual[:dimension]), Fraction())
    simplex_term = l1_radius * min(Fraction(), min(residual[dimension:]))
    raw = rhs_term + box_term + simplex_term
    return {'raw_lower_bound': raw, 'nonnegative_lower_bound': max(Fraction(), raw),
            'rhs_term': rhs_term, 'box_residual_term': box_term,
            'simplex_residual_term': simplex_term, 'residual': residual}
