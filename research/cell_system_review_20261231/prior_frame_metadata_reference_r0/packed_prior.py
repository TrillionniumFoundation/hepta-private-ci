"""Content-only packed-model prior sum, using the Core's exact operation order.

This does not certify a Gaussian quadrature rule or a live model. No native
frame is emitted. Values are positive normal binary64 words, never host floats.
"""
from fractions import Fraction as F
from hashlib import sha256
import struct

N = 33
ONE = 0x3FF0000000000000
WEIGHT_LOW = 0x3EB0000000000000
MODEL_BYTES = 1712


def word_value(word):
    if type(word) is not int or not 0 < word < (0x7FF << 52):
        raise ValueError("positive finite binary64 word required")
    exponent, fraction = word >> 52, word & ((1 << 52) - 1)
    if exponent == 0:
        raise ValueError("normal binary64 required by this bounded helper")
    mantissa, shift = (1 << 52) | fraction, exponent - 1075
    return F(mantissa << shift) if shift >= 0 else F(mantissa, 1 << -shift)


def rne_word(value):
    """Positive normal RNE from a bounded exact Fraction."""
    if (type(value) is not F or value <= 0
            or value.numerator.bit_length() > 4096
            or value.denominator.bit_length() > 4096):
        raise ValueError("bounded positive exact input required")
    numerator, denominator = value.numerator, value.denominator
    exponent = numerator.bit_length() - denominator.bit_length()
    power = F(1 << exponent) if exponent >= 0 else F(1, 1 << -exponent)
    if value < power:
        exponent -= 1
    if not -1022 <= exponent <= 1023:
        raise ValueError("normal binary64 result required")
    shift = 52 - exponent
    if shift >= 0:
        numerator <<= shift
    else:
        denominator <<= -shift
    mantissa, remainder = divmod(numerator, denominator)
    mantissa += int(2 * remainder > denominator
                    or (2 * remainder == denominator and mantissa & 1))
    if mantissa == 1 << 53:
        mantissa >>= 1
        exponent += 1
    if exponent > 1023:
        raise ValueError("binary64 overflow")
    return ((exponent + 1023) << 52) | (mantissa - (1 << 52))


def model_words(model):
    if type(model) is not bytes or len(model) != MODEL_BYTES:
        raise ValueError("exact immutable 1712-byte model required")
    if model[:8] != b"GPMODR00" or struct.unpack_from("<3Q", model, 8) != (1, 33, 64):
        raise ValueError("packed model version/layout")
    if any(model[offset:offset + 32] == bytes(32) for offset in (32, 64, 96)):
        raise ValueError("explicit model/rule content identities required")
    rows = tuple(struct.unpack_from("<33Q", model, offset)
                 for offset in (128, 392, 656, 920, 1184, 1448))
    ranges = ((0x3FE0000000000001, 0x3FEFFC0000000000),
              (0x3F40000000000000, 0x3FDFFFFFFFFFFFFF),
              (0x3F40000000000000, 0x3FDFFFFFFFFFFFFF),
              (0x3FE0000000000000, 0x3FEFFC0000000000),
              (WEIGHT_LOW, ONE), (WEIGHT_LOW, ONE))
    if any(not low <= value <= high
           for row, (low, high) in zip(rows, ranges, strict=True) for value in row):
        raise ValueError("original Core numeric model domain")
    if any(rne_word(1 - word_value(value)) != complement
           for values, complements in ((rows[0], rows[1]), (rows[2], rows[3]))
           for value, complement in zip(values, complements, strict=True)):
        raise ValueError("stored complement does not match original RNE rule")
    return rows


def seed_prior_sum_word(model):
    """Same 1089 rounded products and odd-carry pairwise tree as gp_seed."""
    rows = model_words(model)
    level = [rne_word(word_value(p) * word_value(h))
             for p in rows[4] for h in rows[5]]
    while len(level) > 1:
        level = [rne_word(word_value(level[i]) + word_value(level[i + 1]))
                 if i + 1 < len(level) else level[i]
                 for i in range(0, len(level), 2)]
    if not 0x3D70000000000000 <= level[0] <= 0x40A0000000000000:
        raise ValueError("original Core raw prior sum domain")
    return level[0]


def inspect_prior_pair(old_model, new_model):
    """Only structural prior-only compatibility, never an adoption permission."""
    model_words(old_model)
    model_words(new_model)
    if old_model[:32] != new_model[:32] or old_model[128:1184] != new_model[128:1184]:
        raise ValueError("layout, ordered nodes or dynamics changed")
    if old_model != new_model and old_model[32:64] == new_model[32:64]:
        raise ValueError("changed complete model reuses old opaque tag")
    return {"old_complete_model_sha256": sha256(old_model).hexdigest(),
            "new_complete_model_sha256": sha256(new_model).hexdigest(),
            "old_rule_claims": old_model[64:128].hex(),
            "new_rule_claims": new_model[64:128].hex(),
            "old_prior_sum_word": seed_prior_sum_word(old_model),
            "new_prior_sum_word": seed_prior_sum_word(new_model),
            "numeric_node_arrays_equal": True,
            "continuous_quadrature_or_authority_proved": False}
