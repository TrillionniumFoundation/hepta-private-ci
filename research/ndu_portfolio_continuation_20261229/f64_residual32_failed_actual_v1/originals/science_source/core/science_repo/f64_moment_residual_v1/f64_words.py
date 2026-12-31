"""IEEE-754 binary64 words decoded without host floating-point arithmetic."""
from .contract import MIN_SCALE_WORD


def decode_word(word, arithmetic):
    work = arithmetic.work
    work.check(type(word) is int and 0 <= word < 1 << 64, "F64_WORD")
    exponent = (word >> 52) & 0x7ff
    fraction = word & ((1 << 52) - 1)
    work.check(exponent != 0x7ff, "F64_NONFINITE")
    mantissa = fraction if exponent == 0 else fraction | (1 << 52)
    power = -1074 if exponent == 0 else exponent - 1075
    signed = -mantissa if word >> 63 else mantissa
    if power < 0:
        return arithmetic.rational(signed, 1 << -power)
    return arithmetic.rational(signed << power)


def minimum_scale(arithmetic):
    return decode_word(MIN_SCALE_WORD, arithmetic)


def ceil_nonnegative_word(value, upper_word, arithmetic):
    """Smallest nonnegative finite F64 word at least value; no float conversion."""
    work = arithmetic.work
    zero = arithmetic.rational(0)
    upper_value = decode_word(upper_word, arithmetic)
    work.check(upper_word < 1 << 63, "CEIL_WORD_SIGN")
    work.check(arithmetic.compare(value, zero) >= 0, "CEIL_NEGATIVE")
    work.check(arithmetic.compare(value, upper_value) <= 0, "CEIL_UPPER_DOMAIN")
    if arithmetic.compare(value, zero) == 0:
        return 0
    lower, upper = 0, upper_word
    for _ in range(63):
        if lower >= upper:
            break
        work.begin("f64_bisect_index")
        middle = (lower + upper) // 2
        work.done()
        represented = decode_word(middle, arithmetic)
        if arithmetic.compare(represented, value) < 0:
            lower = middle + 1
        else:
            upper = middle
    work.check(lower == upper, "CEIL_INDEX_INCOMPLETE")
    work.check(arithmetic.compare(decode_word(lower, arithmetic), value) >= 0,
               "CEIL_POSTCONDITION")
    if lower:
        work.check(arithmetic.compare(decode_word(lower - 1, arithmetic), value) < 0,
                   "CEIL_MINIMALITY")
    return lower
