"""Source-only exact saved-rational to fixed dyadic potential bridge.
No value recurrence, fractions.Fraction module, native call, parameter edit or eta search.
Calling the functions still performs newly counted bounded integer rational operations.
"""
import math
import re
import struct

GRID_K = 45
MAX_RATIONAL_BITS = 1024
MAX_RATIONAL_CHARS = 640
_CANON = re.compile(r"-?(?:0|[1-9][0-9]*)(?:/[1-9][0-9]*)?")

def need(ok, message):
    if not ok:
        raise ValueError(message)

def count(cost, name, amount=1):
    cost[name] = cost.get(name, 0) + amount

def parse_saved_rational(text, cost):
    need(type(text) is str and 0 < len(text) <= MAX_RATIONAL_CHARS
         and _CANON.fullmatch(text) is not None, "bounded canonical rational text")
    parts = text.split("/")
    n = int(parts[0]); d = int(parts[1]) if len(parts) == 2 else 1
    need(d > 0 and abs(n).bit_length() <= MAX_RATIONAL_BITS
         and d.bit_length() <= MAX_RATIONAL_BITS, "explicit rational input capacity")
    need(math.gcd(abs(n), d) == 1, "saved normalized rational")
    need((str(n) if d == 1 else str(n) + "/" + str(d)) == text,
         "exact original canonical spelling")
    count(cost, "saved_rational_parses")
    return n, d

def f64_grid_integer(word):
    """Exact finite F64 word value on the 2^-1074 grid; signed zero becomes 0."""
    need(type(word) is int and 0 <= word < (1 << 64), "one F64 word")
    exponent = (word >> 52) & 2047
    mantissa = word & ((1 << 52) - 1)
    need(exponent != 2047, "finite F64 word")
    if exponent:
        mantissa |= 1 << 52
        magnitude = mantissa << (exponent - 1)
    else:
        magnitude = mantissa
    return -magnitude if word >> 63 else magnitude

def exact_dyadic_word(z, cost):
    """Encode z*2^-45 without rounding; reject unrepresentable or infinite values."""
    need(type(z) is int, "integer grid coordinate")
    if z == 0:
        word = 0
    else:
        magnitude = abs(z)
        bits = magnitude.bit_length()
        exponent = bits - 1 - GRID_K
        # A nonzero integer times 2^-45 is normal; no subnormal round-down path.
        need(-45 <= exponent <= 1023, "normal finite exact grid point")
        if bits <= 53:
            mantissa = magnitude << (53 - bits)
        else:
            shift = bits - 53
            need(magnitude & ((1 << shift) - 1) == 0, "grid point exactly F64 representable")
            mantissa = magnitude >> shift
        need((1 << 52) <= mantissa < (1 << 53), "normalized exact significand")
        word = ((1 if z < 0 else 0) << 63) | ((exponent + 1023) << 52) | (mantissa - (1 << 52))
    # Independent integer decoding checks the entire stored word against the intended dyadic.
    need(f64_grid_integer(word) == (z << (1074 - GRID_K)), "stored F64 word exact dyadic identity")
    count(cost, "exact_potential_words")
    return word

def stored_json_f64_word(value, cost):
    """Same stored-word semantics as frozen_value_core.stored_word, preserving raw F64 bits."""
    need(type(value) in (int, float), "original stored numeric word, not bool")
    try:
        word = int.from_bytes(struct.pack("<d", value), "little")
    except (OverflowError, struct.error) as error:
        raise ValueError("original finite F64 word") from error
    grid = f64_grid_integer(word)
    if type(value) is int:
        need(grid == (value << 1074), "original integer converts to F64 exactly")
    count(cost, "original_JSON_F64_word_reads")
    return word

def compile_bounds(value_texts, ticks, cost):
    """Read each saved V once and produce both fixed lower and upper potential vectors."""
    need(type(value_texts) is list and len(value_texts) == len(ticks) and 0 < len(ticks) <= 1536,
         "complete bounded saved value and clock vector")
    rationals = []
    lower_words = bytearray(); upper_words = bytearray()
    lower_grid = []; upper_grid = []
    for text, tick in zip(value_texts, ticks):
        need(type(tick) is int and 0 <= tick <= 6, "fixed original tick")
        n, d = parse_saved_rational(text, cost)
        floor, remainder = divmod(n << GRID_K, d)
        ceil = floor + (1 if remainder else 0)
        height = 6 - tick
        lo, hi = floor - height, ceil + height
        need(lo * d <= (n << GRID_K) <= hi * d, "exact saved value enclosed")
        count(cost, "fixed_floor_ceil_pairs")
        lower_words.extend(exact_dyadic_word(lo, cost).to_bytes(8, "little"))
        upper_words.extend(exact_dyadic_word(hi, cost).to_bytes(8, "little"))
        rationals.append((n, d)); lower_grid.append(lo); upper_grid.append(hi)
    return {"rationals": rationals, "lower_words": bytes(lower_words), "upper_words": bytes(upper_words),
            "lower_grid": lower_grid, "upper_grid": upper_grid}

def verify_terminal_saved_value(rational, reward_word, cost):
    n, d = rational
    need((n << 1074) == f64_grid_integer(reward_word) * d,
         "selected terminal saved V equals original F64 reward exactly")
    count(cost, "terminal_saved_V_to_original_reward_bindings")

def strict_negative_root_bound(r3_lower_grid, r1_upper_grid, cost):
    """Positive returned dyadic proves V_R3(root)-V_R1(root)>0 after BOTH complete graph gates."""
    need(type(r3_lower_grid) is type(r1_upper_grid) is int, "two exact root grid coordinates")
    difference = r3_lower_grid - r1_upper_grid
    count(cost, "fixed_root_enclosure_comparisons")
    return {"strict_loss_enclosure": difference > 0, "r3_lower_minus_r1_upper_grid": str(difference),
            "grid_denominator_power_two": GRID_K,
            "interpretation_requires_all_source_and_lower_upper_row_gates": True}
