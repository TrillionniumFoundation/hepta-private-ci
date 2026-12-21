"""Exact nearest finite binary32 point in a coordinate interval; no model calls.

Inputs are exact rationals. The parent is an existing finite binary32 word.
The query must lie within the finite binary32 range. Signed zero is a value
tie; a zero query is canonicalized to +0. All other midpoint ties use the
stored significand's even low bit, including underflow to signed zero.
"""
from fractions import Fraction

MIN_KEY = 0x00800000
MAX_KEY = 0xFF7FFFFF


def word_from_key(key):
    if not MIN_KEY <= key <= MAX_KEY:
        raise ValueError("finite binary32 key required")
    return key ^ 0x80000000 if key & 0x80000000 else (~key) & 0xFFFFFFFF


def key_from_word(word):
    if not isinstance(word, int) or not 0 <= word <= 0xFFFFFFFF:
        raise ValueError("binary32 storage word required")
    key = (~word) & 0xFFFFFFFF if word & 0x80000000 else word ^ 0x80000000
    if not MIN_KEY <= key <= MAX_KEY:
        raise ValueError("finite binary32 word required")
    return key


def exact_value(word):
    key_from_word(word)
    exponent = (word >> 23) & 255
    fraction = word & 0x7FFFFF
    significand = fraction if exponent == 0 else (1 << 23) + fraction
    power = -149 if exponent == 0 else exponent - 150
    magnitude = Fraction(significand << power) if power >= 0 else Fraction(significand, 1 << (-power))
    return -magnitude if word & 0x80000000 else magnitude


MIN_VALUE = exact_value(word_from_key(MIN_KEY))
MAX_VALUE = exact_value(word_from_key(MAX_KEY))


def ceil_word(value):
    """Least finite F32 value >= value; reject an empty upper tail."""
    value = Fraction(value)
    if value > MAX_VALUE:
        raise ValueError("no finite binary32 upper endpoint")
    left, right = MIN_KEY, MAX_KEY
    while left < right:
        middle = (left + right) // 2
        if exact_value(word_from_key(middle)) >= value:
            right = middle
        else:
            left = middle + 1
    return word_from_key(left)


def floor_word(value):
    """Greatest finite F32 value <= value; reject an empty lower tail."""
    value = Fraction(value)
    if value < MIN_VALUE:
        raise ValueError("no finite binary32 lower endpoint")
    left, right = MIN_KEY, MAX_KEY
    while left < right:
        middle = (left + right + 1) // 2
        if exact_value(word_from_key(middle)) <= value:
            left = middle
        else:
            right = middle - 1
    return word_from_key(left)


def rn32_word(value):
    """Exact round-to-nearest, ties-to-even for a query in the finite range."""
    value = Fraction(value)
    if not MIN_VALUE <= value <= MAX_VALUE:
        raise ValueError("query outside finite binary32 range")
    if value == 0:
        return 0
    lower, upper = floor_word(value), ceil_word(value)
    dl, du = value - exact_value(lower), exact_value(upper) - value
    if dl < du:
        return lower
    if du < dl:
        return upper
    if exact_value(lower) == exact_value(upper):
        return lower
    if (lower & 1) == 0 and (upper & 1) == 1:
        return lower
    if (upper & 1) == 0 and (lower & 1) == 1:
        return upper
    raise ValueError("adjacent midpoint must have one even significand")


def project_coordinate(parent_word, eta, query):
    """RN32(query), then clip to inward F32 endpoints of parent +/- eta."""
    parent, eta, query = exact_value(parent_word), Fraction(eta), Fraction(query)
    if eta < 0:
        raise ValueError("nonnegative eta required")
    lower, upper = ceil_word(parent - eta), floor_word(parent + eta)
    lo, hi = exact_value(lower), exact_value(upper)
    if not parent - eta <= lo <= parent <= hi <= parent + eta:
        raise ValueError("parent-containing inward interval")
    rounded = rn32_word(query)
    rounded_value = exact_value(rounded)
    stored = lower if rounded_value < lo else upper if rounded_value > hi else rounded
    value = exact_value(stored)
    if not parent - eta <= value <= parent + eta:
        raise ValueError("stored box membership")
    # On a sorted 1D lattice, nearest valid immediate neighbors suffice.
    error = abs(value - query)
    key = key_from_word(stored)
    neighbor_checks = []
    for direction in (-1, 1):
        neighbor_key = key + direction
        while MIN_KEY <= neighbor_key <= MAX_KEY:
            neighbor_word = word_from_key(neighbor_key)
            neighbor_value = exact_value(neighbor_word)
            if neighbor_value != value:
                if lo <= neighbor_value <= hi:
                    neighbor_error = abs(neighbor_value - query)
                    if neighbor_error < error:
                        raise ValueError("nearest valid lattice neighbor violated")
                    neighbor_checks.append((neighbor_word, neighbor_error))
                break
            neighbor_key += direction
    return {"parent_word": parent_word, "lower_word": lower, "upper_word": upper,
            "rn32_word": rounded, "stored_word": stored, "clipped": stored != rounded,
            "parent": parent, "query": query, "lower": lo, "upper": hi,
            "stored": value, "absolute_query_error": error,
            "nearest_neighbor_checks": neighbor_checks}
