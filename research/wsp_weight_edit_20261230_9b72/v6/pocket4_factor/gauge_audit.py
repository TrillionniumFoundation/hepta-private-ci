"""Rank-one F32 parameter gauge checks, not inference or model qualification.

The scalar is the single output-row LoRA B. This module only transforms bytes
supplied to it in memory. It does not read checkpoints or write candidate files.
"""
from fractions import Fraction
import math
import struct


class GaugeRefusal(ValueError):
    pass


def pack_f32(value):
    try:
        return struct.pack('<f', value)
    except OverflowError:
        return struct.pack('<f', math.copysign(math.inf, value))


def unpack_f32(raw):
    return struct.unpack('<f', raw)[0]


def scalar_multiply_f32(left, right):
    """IEEE F32 multiplication through an exact F64 product of two F32 values."""
    return unpack_f32(pack_f32(left * right))


def _scale_word(word, exponent):
    value = unpack_f32(word)
    if not math.isfinite(value):
        raise GaugeRefusal('NONFINITE_SOURCE_PARAMETER')
    scaled_word = pack_f32(math.ldexp(value, exponent))
    scaled = unpack_f32(scaled_word)
    if not math.isfinite(scaled):
        raise GaugeRefusal('PARAMETER_SCALE_OVERFLOW')
    exact_scale = Fraction(2) ** exponent
    if Fraction.from_float(scaled) != Fraction.from_float(value) * exact_scale:
        raise GaugeRefusal('PARAMETER_SCALE_LOST_BITS')
    if pack_f32(math.ldexp(scaled, -exponent)) != word:
        raise GaugeRefusal('PARAMETER_SCALE_ROUNDTRIP_CHANGED_BITS')
    return scaled_word


def audit_scalar_row_gauge(a_raw, b_raw, exponent):
    """Return isolated proposed factor bytes and a parameter certificate.

    Exact finite parameter scaling does not establish equivalence of two-stage
    floating inference. That remains a separate gate for all callers.
    """
    if type(exponent) is not int or not -128 <= exponent <= 128:
        raise GaugeRefusal('BOUNDED_INTEGER_EXPONENT_REQUIRED')
    if type(a_raw) is not bytes or type(b_raw) is not bytes:
        raise GaugeRefusal('IMMUTABLE_BYTES_REQUIRED')
    if not 1 <= len(a_raw) // 4 <= 768 or len(a_raw) % 4 or len(b_raw) != 4:
        raise GaugeRefusal('SCALAR_ROW_F32_SHAPE_REQUIRED')
    proposed_a = b''.join(_scale_word(a_raw[i:i+4], exponent) for i in range(0, len(a_raw), 4))
    proposed_b = _scale_word(b_raw, -exponent)
    old_b, new_b = Fraction.from_float(unpack_f32(b_raw)), Fraction.from_float(unpack_f32(proposed_b))
    for offset in range(0, len(a_raw), 4):
        old_a = Fraction.from_float(unpack_f32(a_raw[offset:offset+4]))
        new_a = Fraction.from_float(unpack_f32(proposed_a[offset:offset+4]))
        if old_a * old_b != new_a * new_b:
            raise GaugeRefusal('EXACT_EFFECTIVE_ROW_CHANGED')
    return proposed_a, proposed_b, {
        'schema': 'hepta.laya.scalar-row-gauge-parameter-audit.v1',
        'a_elements': len(a_raw)//4, 'power_of_two_exponent': exponent,
        'parameter_rescales_exact_finite': True, 'parameter_bits_roundtrip': True,
        'exact_real_effective_row_preserved': True,
        'factorized_floating_inference_equivalence': 'UNPROVED',
        'optimizer_state_migrated': False, 'production_eligible': False,
        'actual_checkpoint_read': False, 'quality_evaluated': False,
    }
