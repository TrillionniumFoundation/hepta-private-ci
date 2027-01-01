"""Exact interpretation and finite retention of original floating-point words."""
from fractions import Fraction
import struct
import sys

from .profile import CAP, STATE_BYTES


def finite_binary64(raw):
    if type(raw) is not bytes or len(raw) != 8:
        raise TypeError("one original binary64 word required")
    bits = int.from_bytes(raw, "little")
    exponent, mantissa = (bits >> 52) & 2047, bits & ((1 << 52) - 1)
    if exponent == 2047:
        raise ValueError("finite binary64 word required")
    sign = -1 if bits >> 63 else 1
    if exponent == 0:
        numerator, power = sign * mantissa, -1074
    else:
        numerator, power = sign * ((1 << 52) + mantissa), exponent - 1075
    return (Fraction(numerator << power) if power >= 0
            else Fraction(numerator, 1 << -power))


def scalar_word(value):
    if type(value) is not float:
        raise TypeError("original Python float scalar required")
    raw = struct.pack("<d", value)
    finite_binary64(raw)
    return raw


def state_record(state, name, history, predicted_duration):
    if sys.byteorder != "little":
        raise ValueError("original little-endian binary64 runtime required")
    if (type(state.ticks) is not int or not 0 <= state.ticks <= 8
            or type(state.model_id) is not str or len(state.model_id) != 64):
        raise ValueError("fixed state identity/clock required")
    arrays = (state.lower, state.upper)
    for array in arrays:
        if (array.shape != (CAP + 1, 4) or array.dtype.str != "<f8"
                or not array.flags.c_contiguous or array.flags.writeable):
            raise ValueError("original readonly contiguous (25,4) binary64 array required")
    raw = (struct.pack("<Q", state.ticks) + arrays[0].tobytes(order="C")
           + arrays[1].tobytes(order="C")
           + b"".join(scalar_word(x) for x in
                      (state.lost_lower, state.lost_upper,
                       state.cumulative_lower, state.cumulative_upper)))
    if len(raw) != STATE_BYTES:
        raise ArithmeticError("fixed state byte length changed")
    return dict(name=name, history=history, predicted_duration=predicted_duration,
                model_id=state.model_id, ticks=state.ticks,
                dtype="<f8", shape=(25, 4), raw_hex=raw.hex())


PAIR_FIELDS = ("retained_joint", "lost_joint", "cumulative_first_exit",
               "prior_tail", "p_plus_interval")
SCALAR_FIELDS = ("interval_width", "truncation_mass_upper",
                 "retained_numerical_width", "retained_conditioned_p_plus")


def summary_record(value):
    if type(value) is not dict or set(value) != set(PAIR_FIELDS + SCALAR_FIELDS + ("ticks",)):
        raise ValueError("original summary schema changed")
    if type(value["ticks"]) is not int or not 0 <= value["ticks"] <= 8:
        raise ValueError("summary clock outside fixed tree")
    record = {"ticks": value["ticks"]}
    for key in PAIR_FIELDS:
        pair = value[key]
        if type(pair) is not list or len(pair) != 2:
            raise ValueError("original two-word summary field required")
        record[key] = tuple(scalar_word(x).hex() for x in pair)
    for key in SCALAR_FIELDS:
        record[key] = scalar_word(value[key]).hex()
    return record


def decoded_pair(summary, key):
    words = summary[key]
    values = tuple(finite_binary64(bytes.fromhex(word)) for word in words)
    if len(values) != 2 or not 0 <= values[0] <= values[1] <= 2:
        raise ValueError("ordered nonnegative bounded summary pair required")
    return values
