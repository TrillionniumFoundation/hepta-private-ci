"""Outward interval construction of a bounded normal-CDF polynomial family.

The runtime constants are binary64. mpmath interval arithmetic is used only by
this offline source constructor, not by the HIA evaluation path.
"""

from fractions import Fraction
import math
from numbers import Real

import mpmath as mp


DEGREE = 32
INTERVALS = 8


def endpoints(value):
    return mp.mpf(value._mpi_[0]), mp.mpf(value._mpi_[1])


def exact_float(value):
    fraction = Fraction.from_float(value)
    return mp.iv.mpf(fraction.numerator) / fraction.denominator


def upper(value):
    return endpoints(value)[1]


def positive_up(value):
    """Round an interval upper endpoint upward to a positive binary64 bound."""
    bound = float(upper(value))
    if mp.mpf(bound) < upper(value):
        bound = math.nextafter(bound, math.inf)
    return bound


def rounded(value):
    lo, hi = endpoints(value)
    result = float(lo)
    if result.hex() != float(hi).hex():
        raise ArithmeticError("interval does not determine a unique F64 constant")
    return result


def normal_tail_center(center):
    """Enclose Q(center) by integrating the exp series with an alternating tail."""
    c = mp.iv.mpf(center)
    term, total = c, c
    # Includes terms k=0,...,255. From k=256 onward magnitudes decrease.
    for k in range(1, 256):
        term = -term * c * c * (2 * k - 1) / (2 * k * (2 * k + 1))
        total += term
    next_term = -term * c * c * 511 / (512 * 513)
    if endpoints(next_term)[0] < 0:
        raise ArithmeticError("unexpected alternating-series remainder sign")
    integral = total + mp.iv.mpf([0, upper(next_term)])
    return mp.iv.mpf(1) / 2 - integral / mp.iv.sqrt(2 * mp.iv.pi)


def construct():
    """Return frozen coefficients and analytic/rounding upper bounds per bin."""
    mp.mp.dps = 110
    mp.iv.dps = 100
    h, radius = mp.iv.mpf(1) / 2, mp.iv.mpf(2)
    unit = mp.iv.mpf(2) ** -53
    gamma = (2 * DEGREE * unit) / (1 - 2 * DEGREE * unit)
    rho = h / radius
    rows = []
    for index in range(INTERVALS):
        center = index + .5
        c = mp.iv.mpf(center)
        density = mp.iv.exp(-c * c / 2) / mp.iv.sqrt(2 * mp.iv.pi)
        q = [mp.iv.mpf(1)]
        for n in range(DEGREE - 1):
            q.append((-c * q[-1] - (q[-2] if n else 0)) / (n + 1))
        analytic = [normal_tail_center(center)]
        analytic += [-density * q[n] / (n + 1) for n in range(DEGREE)]
        values = [rounded(item) for item in analytic]
        # The derivative constants are derived from the stored CDF polynomial.
        derivatives = [-float(k * values[k]) for k in range(1, DEGREE + 1)]
        derivative_exact = [-k * analytic[k] for k in range(1, DEGREE + 1)]
        cdf_coeff_error = sum(abs(exact_float(a) - b) * h ** k
                              for k, (a, b) in enumerate(zip(values, analytic)))
        derivative_coeff_error = sum(abs(exact_float(a) - b) * h ** k
                                     for k, (a, b) in enumerate(zip(derivatives, derivative_exact)))
        cdf_abs_sum = sum(abs(exact_float(a)) * h ** k for k, a in enumerate(values))
        derivative_abs_sum = sum(abs(exact_float(a)) * h ** k
                                 for k, a in enumerate(derivatives))
        majorant = density * mp.iv.exp(c * radius + radius * radius / 2)
        cdf_tail = majorant * h * rho ** DEGREE / ((DEGREE + 1) * (1 - rho))
        derivative_tail = majorant * rho ** DEGREE / (1 - rho)
        # Subtracting a half-integer can introduce at most 2^-54 absolute error.
        # Global density and density-slope bounds below are deliberately loose.
        coordinate_cdf = mp.iv.mpf(2) ** -54 / mp.iv.sqrt(2 * mp.iv.pi)
        coordinate_derivative = mp.iv.mpf(2) ** -54
        underflow = 256 * mp.iv.mpf(2) ** -1074
        cdf_error = cdf_tail + cdf_coeff_error + gamma * cdf_abs_sum + coordinate_cdf + underflow
        # Positive x uses a final rounded subtraction from one.
        cdf_error += unit
        derivative_error = (derivative_tail + derivative_coeff_error
                            + gamma * derivative_abs_sum + coordinate_derivative + underflow)
        rows.append(dict(index=index, center=center,
                         cdf_coefficients_hex=[a.hex() for a in values],
                         derivative_coefficients_hex=[a.hex() for a in derivatives],
                         cdf_truncation_bound=positive_up(cdf_tail),
                         derivative_truncation_bound=positive_up(derivative_tail),
                         cdf_total_bound=positive_up(cdf_error),
                         derivative_total_bound=positive_up(derivative_error)))
    return dict(schema="hepta.hcsn.gaussian-taylor-f64.v1", degree=DEGREE,
                domain=[-8., 8.], interval_precision_digits=100,
                center_integral_terms=256, cauchy_radius=2., rows=rows,
                cdf_uniform_absolute_bound=max(row["cdf_total_bound"] for row in rows),
                derivative_uniform_absolute_bound=max(row["derivative_total_bound"] for row in rows))


def evaluate(x, table, derivative=False):
    """Independent host Horner arithmetic using the exact same stored constants."""
    if not isinstance(x, Real) or not math.isfinite(x) or abs(x) > 8:
        raise ValueError("real finite Gaussian argument in [-8,8] required")
    magnitude = abs(float(x))
    row = table["rows"][min(int(magnitude), 7)]
    name = "derivative_coefficients_hex" if derivative else "cdf_coefficients_hex"
    coefficients = [float.fromhex(a) for a in row[name]]
    t = magnitude - row["center"]
    value = coefficients[-1]
    for coefficient in reversed(coefficients[:-1]):
        value = value * t + coefficient
    return value if derivative or math.copysign(1., x) < 0 else 1. - value
