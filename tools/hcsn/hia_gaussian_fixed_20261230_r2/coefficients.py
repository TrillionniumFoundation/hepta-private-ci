"""Outward bounds for a Gaussian primitive using Q58 arguments and Q62 Horner."""
from fractions import Fraction
import math
from numbers import Real
import struct
import mpmath as mp

DEGREE, ARG_BITS, VALUE_BITS = 32, 58, 62


def ends(value):
    return mp.mpf(value._mpi_[0]), mp.mpf(value._mpi_[1])


def upward(value):
    high = ends(value)[1]
    result = float(high)
    return math.nextafter(result, math.inf) if mp.mpf(result) < high else result


def tail_at(x):
    x = mp.iv.mpf(x)
    term, total = x, x
    for k in range(1, 256):
        term = -term * x * x * (2*k-1) / (2*k*(2*k+1))
        total += term
    following = -term * x*x * 511 / (512*513)
    if ends(following)[0] < 0:
        raise ArithmeticError("Unexpected alternating tail sign")
    total += mp.iv.mpf([0, ends(following)[1]])
    return mp.iv.mpf(1)/2 - total / mp.iv.sqrt(2*mp.iv.pi)


def integer_coefficient(value):
    low, high = ends(value * (1 << VALUE_BITS))
    a, b = int(mp.nint(low)), int(mp.nint(high))
    if a != b:
        raise ArithmeticError("Interval does not determine unique nearest integer")
    return a


def construct():
    mp.mp.dps, mp.iv.dps = 110, 100
    iv = mp.iv
    h, radius = iv.mpf(1)/2, iv.mpf(2)
    unit, coordinate = iv.mpf(2)**-VALUE_BITS, iv.mpf(2)**-ARG_BITS
    horner_error = unit * (1-h**DEGREE)/(1-h)
    output_rounding = iv.mpf(2)**-54
    rows = []
    for index in range(8):
        c = iv.mpf(index) + h
        density = iv.exp(-c*c/2)/iv.sqrt(2*iv.pi)
        q = [iv.mpf(1)]
        for n in range(DEGREE-1):
            q.append((-c*q[-1]-(q[-2] if n else 0))/(n+1))
        ideal = [tail_at(index+.5)] + [-density*q[n]/(n+1) for n in range(DEGREE)]
        families = (ideal, [-k*ideal[k] for k in range(1, DEGREE+1)])
        majorant = density*iv.exp(c*radius+radius*radius/2)
        derivative_tail = majorant*(h/radius)**DEGREE/(1-h/radius)
        tail_bounds = (derivative_tail*h/(DEGREE+1), derivative_tail)
        record = dict(index=index, center_q58=(2*index+1)*(1 << (ARG_BITS-1)))
        for name, exact, truncation in zip(("cdf","derivative"), families, tail_bounds):
            coefficients = [integer_coefficient(value) for value in exact]
            coefficient_error = sum(abs(iv.mpf(value)*unit-original)*h**k
                                    for k,(value,original) in enumerate(zip(coefficients,exact)))
            accumulated, largest = iv.mpf(0), iv.mpf(0)
            for coefficient in reversed(coefficients):
                accumulated = h*accumulated + abs(coefficient)
                largest = max(largest, accumulated.b)
            if largest.b >= iv.mpf(2)**63:
                raise ArithmeticError("Signed Q62 Horner can overflow")
            coord_error = coordinate/(iv.sqrt(2*iv.pi)) if name=="cdf" else coordinate
            before_round = truncation + coefficient_error + horner_error + coord_error
            minimum = tail_at(index+1) if name=="cdf" else iv.exp(-iv.mpf(index+1)**2/2)/iv.sqrt(2*iv.pi)
            maximum = tail_at(index) if name=="cdf" else iv.exp(-iv.mpf(index)**2/2)/iv.sqrt(2*iv.pi)
            if (minimum-before_round).a <= 0 or (maximum+before_round).b >= 1:
                raise ArithmeticError("Polynomial output not strictly between zero and one")
            record[name+"_coefficients_q62"] = coefficients
            record[name+"_intermediate_integer_abs_upper"] = int(mp.ceil(ends(largest)[1]))
            record[name+"_truncation_bound"] = upward(truncation)
            record[name+"_coefficient_error_bound"] = upward(coefficient_error)
            record[name+"_pre_encoding_absolute_bound"] = upward(before_round)
            record[name+"_total_bound"] = upward(before_round+output_rounding)
        rows.append(record)
    return dict(schema="hepta.hcsn.gaussian-fixed-q58-q62.v1", degree=DEGREE,
        argument_fraction_bits=ARG_BITS, value_fraction_bits=VALUE_BITS, domain=[-8.,8.],
        interval_precision_digits=100, center_integral_terms=256,
        cdf_uniform_absolute_bound=max(x["cdf_total_bound"] for x in rows),
        derivative_uniform_absolute_bound=max(x["derivative_total_bound"] for x in rows),
        rows=rows,
        assumptions="Outward mpmath interval arithmetic, exact declared integer operations, correct nearest-even Q62-to-binary64 encoder. No whole-backend refinement claim.")


def bits(value):
    return struct.unpack("=Q", struct.pack("=d", float(value)))[0]


def evaluate(x, table, derivative=False):
    if not isinstance(x, Real) or not math.isfinite(x) or abs(x)>8:
        raise ValueError("Real finite Gaussian input in [-8,8] required")
    value = float(x)
    num, den = abs(value).as_integer_ratio()
    argument = (num << ARG_BITS)//den
    row = table["rows"][min(int(abs(value)),7)]
    t = argument-row["center_q58"]
    coefficients = row[("derivative" if derivative else "cdf")+"_coefficients_q62"]
    p = coefficients[-1]
    for c in reversed(coefficients[:-1]):
        product = p*t
        p = (-1 if product<0 else 1)*(abs(product)>>ARG_BITS)+c
    if not derivative and math.copysign(1., value)>0:
        p = (1 << VALUE_BITS)-p
    if not 0 <= p <= (1 << VALUE_BITS):
        raise ArithmeticError("Fixed-point output range")
    return float(Fraction(p,1 << VALUE_BITS))
