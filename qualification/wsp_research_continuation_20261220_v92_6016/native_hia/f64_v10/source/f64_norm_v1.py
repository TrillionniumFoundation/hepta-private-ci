# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Host integer proof of the fixed Q147 radius; not native F64 arithmetic.

Binary64 x is represented exactly as an integer times 2**-1074. The original
E6 center and the exact original rational radius must be supplied by the pinned
checkpoint binder, never replaced by the current/candidate center.
"""
import hashlib
import struct
from fractions import Fraction

from word_patch import finite

WORDS = 147
FRACTION_MASK = (1 << 52) - 1
EXPONENT_MASK = 0x7FF
INTEGER_LIMBS = 66
INTEGER_BITS = 64 * INTEGER_LIMBS
UNITS_EXPONENT = -1074
SQUARED_UNITS_EXPONENT = -2148
PARENT_THETA_SHA = '1683cd02a039d9d16d714418496a2aa9c5694cef270740bef3df2b49da54d38d'
RADIUS_SQUARED_EXACT = '501547100544088579179142412049/1267650600228229401496703205376'


def units(raw_word):
    if type(raw_word) is not int or not 0 <= raw_word < 1 << 64 or not finite(raw_word):
        raise ValueError('finite complete binary64 word required')
    exponent = (raw_word >> 52) & EXPONENT_MASK
    fraction = raw_word & FRACTION_MASK
    magnitude = fraction if exponent == 0 else ((1 << 52) | fraction) << (exponent - 1)
    return -magnitude if raw_word >> 63 else magnitude


def squared_units(value, center):
    if type(value) is not bytes or type(center) is not bytes or len(value) != WORDS * 8 or len(center) != WORDS * 8:
        raise ValueError('exact Q147 binary64 vectors required')
    total = 0
    for (x,), (p,) in zip(struct.iter_unpack('<Q', value), struct.iter_unpack('<Q', center)):
        delta = units(x) - units(p)
        if delta.bit_length() > 2099:
            raise ValueError('binary64 difference bound violated')
        total += delta * delta
        if total.bit_length() > INTEGER_BITS:
            raise ValueError('fixed 66-limb accumulator exceeded')
    # 147 < 2**8 and each squared difference < 2**4198.
    if total.bit_length() > 4206:
        raise ValueError('proved Q147 bound violated')
    return total


def admit_radius(value, original_center, *, radius_squared_exact=RADIUS_SQUARED_EXACT):
    if (type(original_center) is not bytes
            or hashlib.sha256(original_center).hexdigest() != PARENT_THETA_SHA
            or type(radius_squared_exact) is not str or radius_squared_exact != RADIUS_SQUARED_EXACT):
        raise ValueError('the original E6 center and original QP radius are immutable')
    total = squared_units(value, original_center)
    radius = Fraction(radius_squared_exact)
    denominator = radius.denominator
    if radius < 0 or denominator & (denominator - 1):
        raise ValueError('the pinned exact radius square must be nonnegative dyadic')
    shift = denominator.bit_length() - 1
    if shift > 2148:
        raise ValueError('radius scale is outside this fixed contract')
    threshold_units = radius.numerator << (2148 - shift)
    if threshold_units.bit_length() > INTEGER_BITS:
        raise ValueError('fixed radius comparison width exceeded')
    passed = total <= threshold_units
    return {
        'schema': 'hepta.wsp.exact-f64-original-center-q147.v1',
        'passed': passed,
        'center_sha256': PARENT_THETA_SHA,
        'value_sha256': hashlib.sha256(value).hexdigest(),
        'word_count': WORDS,
        'squared_units_exponent': SQUARED_UNITS_EXPONENT,
        'sum_squared_integer': str(total),
        'sum_squared_integer_bits': total.bit_length(),
        'integer_capacity_bits': INTEGER_BITS,
        'radius_squared_exact': radius_squared_exact,
        'f64_parameter_arithmetic_used': False,
        'host_integer_arithmetic': True,
        'norm_scope': 'original-Q147-readout-Euclidean-radius-only',
        'factor_product_budget_evaluated': False,
        'behavior_evaluated': False,
    }
