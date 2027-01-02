"""Bounded stdlib/IEEE-754 qualification; no affine dot or direction decision."""
import math
import struct
import sys

EXPECTED_PYTHON = "3.12.16"
PROFILE = "hepta.stdlib-binary64-exact-input-interpretation.v1"
SENTINELS = (
    0x0000000000000000, 0x8000000000000000,
    0x0000000000000001, 0x8000000000000001,
    0x000fffffffffffff, 0x0010000000000000,
    0x3fefffffffffffff, 0x3ff0000000000000,
    0x3ff0000000000001, 0x7fefffffffffffff,
)
PARAMETERS = {
    "beta_hex": (3602879701896397, 1 << 55),
    "a_H_hex": (2296835809958953, 1 << 51),
    "lambda_hex": (5764607523034235, 1 << 60),
}


def integer_word_ratio(word):
    """Decode sign/exponent/fraction without floating arithmetic."""
    if type(word) is not int or not 0 <= word < (1 << 64):
        raise ValueError("unsigned binary64 word")
    exponent = (word >> 52) & 2047
    fraction = word & ((1 << 52) - 1)
    if exponent == 2047:
        raise ValueError("nonfinite binary64 word")
    numerator = fraction if exponent == 0 else (1 << 52) + fraction
    shift = -1074 if exponent == 0 else exponent - 1075
    if word >> 63:
        numerator = -numerator
    numerator, denominator = (numerator << shift, 1) if shift >= 0 else (numerator, 1 << -shift)
    common = math.gcd(numerator, denominator)
    return numerator // common, denominator // common


def check_word(word, counters):
    value = struct.unpack("<d", struct.pack("<Q", word))[0]
    counters["binary64_reinterpretations"] += 1
    actual = value.as_integer_ratio()
    counters["float_as_integer_ratio_calls"] += 1
    expected = integer_word_ratio(word)
    counters["independent_integer_word_decodes"] += 1
    if actual != expected or struct.unpack("<Q", struct.pack("<d", value))[0] != word:
        raise ValueError("IEEE word/ratio/roundtrip disagreement")
    counters["word_comparisons_completed"] += 1
    return actual


def qualify(parameter_words, bound=None):
    if sys.version.split()[0] != EXPECTED_PYTHON:
        raise ValueError("new frozen stdlib interpreter version")
    if (sys.float_info.radix, sys.float_info.mant_dig,
            sys.float_info.max_exp, sys.float_info.min_exp) != (2, 53, 1024, -1021):
        raise ValueError("binary64 float format")
    if "torch" in sys.modules or "numpy" in sys.modules:
        raise ValueError("stdlib-only execution contract")
    counters = dict(binary64_reinterpretations=0, float_as_integer_ratio_calls=0,
                    independent_integer_word_decodes=0, word_comparisons_completed=0,
                    nonfinite_or_bool_rejections=0, parameter_comparisons=0)
    sentinels = []
    for word in SENTINELS:
        pair = check_word(word, counters)
        sentinels.append(dict(word_hex=format(word, "016x"),
                             numerator=str(pair[0]), denominator=str(pair[1])))
    for word in (True, 0x7ff0000000000000, 0xfff0000000000000, 0x7ff8000000000001):
        try:
            integer_word_ratio(word)
        except ValueError:
            counters["nonfinite_or_bool_rejections"] += 1
        else:
            raise ValueError("invalid word was accepted")
    for name, pair in PARAMETERS.items():
        value = float.fromhex(parameter_words[name])
        word = struct.unpack("<Q", struct.pack("<d", value))[0]
        if check_word(word, counters) != pair:
            raise ValueError("fixed NDU parameter binary word")
        counters["parameter_comparisons"] += 1
    arrays = []
    if bound is not None:
        for name, array in (("hidden", bound.hidden), ("weight", bound.weight), ("bias", bound.bias)):
            completed = 0
            for word in array.words:
                check_word(word, counters)
                completed += 1
            arrays.append(dict(array=name, completed_words=completed))
        if sum(x["completed_words"] for x in arrays) != 270336:
            raise ValueError("all three authenticated saved arrays")
    return dict(schema=PROFILE, passed=True, python=sys.version,
                sentinels=sentinels, actual_input_arrays=arrays, counters=counters,
                parameter_ratios={k:dict(numerator=str(v[0]), denominator=str(v[1]))
                                  for k,v in PARAMETERS.items()},
                zero_sign_checked_by_word_roundtrip=True,
                scope="declared sentinels, fixed parameters, and every supplied immutable input word",
                model_calls=0, affine_dot_terms=0, direction_decisions=0,
                tanh_calls=0, inverse_root_calls=0, fits_or_svd=0,
                torch_imported=False, numpy_imported=False)
