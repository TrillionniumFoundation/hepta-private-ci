"""Directed rational bounds for saved nonpositive binary64 log-weight words.

Only the fixed word-real exponential is enclosed. No libm exp/log, original
project module, model, native solver, codec, or reward evaluation is called.
"""
from fractions import Fraction
import math
import re
import struct

PRECISION = 192
SCALE = 1 << PRECISION
TERMS = 48
MAX_LOG_ABS = 32
MAX_ROW = 8
MAX_FRACTION_BITS = 65536


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def saved_word(word):
    require(type(word) is str and re.fullmatch(r"[0-9a-f]{16}", word),
            "One complete lower-case little-endian binary64 word")
    number = struct.unpack("<d", bytes.fromhex(word))[0]
    require(math.isfinite(number), "Finite positive-support log weight")
    value = Fraction(*number.as_integer_ratio())
    require(-MAX_LOG_ABS <= value <= 0, "Declared nonpositive log domain [-32,0]")
    return value


def floor_scaled(value):
    return (value.numerator * SCALE) // value.denominator


def ceil_scaled(value):
    return -((-value.numerator * SCALE) // value.denominator)


def exp_negative_word(word):
    """Enclose exp(ell) by alternating Taylor and outward dyadic squaring."""
    ell = saved_word(word)
    x = -ell
    squarings = 0
    while x > Fraction(1, 4):
        x /= 2
        squarings += 1
    require(squarings <= 7, "Declared range-reduction bound")
    term = total = Fraction(1)
    lower = upper = Fraction(1)
    for k in range(1, TERMS + 1):
        term = -term * x / k
        total += term
        require(max(abs(total.numerator).bit_length(), total.denominator.bit_length(),
                    abs(term.numerator).bit_length(), term.denominator.bit_length())
                <= MAX_FRACTION_BITS, "Exact alternating-series integer bound")
        if k % 2:
            lower = total
        else:
            upper = total
    require(0 < lower <= upper <= 1, "Positive alternating endpoints")
    lo, hi = floor_scaled(lower), ceil_scaled(upper)
    for _ in range(squarings):
        lo = (lo * lo) // SCALE
        hi = (hi * hi + SCALE - 1) // SCALE
        require(0 < lo <= hi <= SCALE, "Positive outward dyadic endpoints")
    return {
        "word": word, "log_value": pair(ell),
        "lower": pair(Fraction(lo, SCALE)),
        "upper": pair(Fraction(hi, SCALE)),
        "range_squarings": squarings,
        "alternating_terms": TERMS,
        "dyadic_precision_bits": PRECISION,
    }


def row_mass(words, *, eta, maximum_zero_abs):
    """A sufficient rigorous raw-zero gate, conditional on this exact log row.

    All positive-support entries must be supplied by the caller's source
    contract. This function does not establish that support or its provenance.
    The source-specific caller must bind the original complete log row.
    """
    require(type(words) is list and 1 <= len(words) <= MAX_ROW, "Finite complete support row")
    require(type(eta) is Fraction and eta > 0, "Exact positive risk coefficient")
    require(type(maximum_zero_abs) is Fraction and maximum_zero_abs >= 0,
            "Declared exact nonnegative zero-return threshold")
    terms = [exp_negative_word(word) for word in words]
    decode = lambda value: Fraction(int(value[0]), int(value[1]))
    lo = sum((decode(t["lower"]) for t in terms), Fraction(0))
    hi = sum((decode(t["upper"]) for t in terms), Fraction(0))
    require(0 < lo <= hi, "Positive finite mass interval")
    epsilon = max(abs(lo - 1), abs(hi - 1))
    bound = epsilon / (eta * (1 - epsilon)) if epsilon < 1 else None
    return {
        "schema": "ndu.saved-log-word.mass-enclosure.v1",
        "log_words": words.copy(), "eta": pair(eta),
        "mass_lower": pair(lo), "mass_upper": pair(hi),
        "symmetric_mass_error": pair(epsilon),
        "raw_zero_abs_bound": None if bound is None else pair(bound),
        "maximum_zero_abs": pair(maximum_zero_abs),
        "admitted": bound is not None and bound <= maximum_zero_abs,
        "word_exponential_enclosures": terms,
        "new_model_native_codec_J_evaluations": 0,
        "IEEE_log_or_exp_correct_rounding_assumed": False,
        "complete_source_support_proved_here": False,
        "machine_backup_monotonicity_proved_here": False,
    }
