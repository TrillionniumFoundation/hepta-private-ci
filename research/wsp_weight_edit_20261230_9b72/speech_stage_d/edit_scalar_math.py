"""Prepared stage-C integer/rational helper; no top-level data or model work.

The controller must preload the frozen stage-B scalar_arithmetic bytes. No
floating-point arithmetic selects M2, L, eta or quality signs in this module.
"""
from fractions import Fraction
import hashlib

from scalar_arithmetic import (SQRT_BITS, binary64_ratio, exact_binary64,
                               require, sqrt_interval)


BETA = Fraction(3602879701896397, 36028797018963968)
MAX_FINITE_POSITIVE_WORD = 0x7FEFFFFFFFFFFFFF
ONE_WORD = 0x3FF0000000000000
GRID_BITS = 1074


def guard_call(guard):
    if guard is not None:
        guard()


def bounded_fraction(value):
    require(type(value) in (int, Fraction), "exact integer or Fraction, no float")
    result = Fraction(value)
    require(result.numerator.bit_length() <= 16384
            and result.denominator.bit_length() <= 16384, "bounded exact ratio")
    return result


def a64_limit():
    return sum((Fraction(1, (2 * n + 1) * 3 ** (2 * n + 1))
                for n in range(64)), Fraction(0))


def exact_train_m2(z_words, lengths, row_width=4096, guard=None):
    """Mean of per-row valid-prefix means, using original binary64 z.

    Supports bounded public controls with fewer rows. Padding is excluded and
    is not decoded. The production wrapper below separately requires 64x4096.
    No per-row moment or coordinate is returned.
    """
    require(type(z_words) in (tuple, list) and type(lengths) in (tuple, list),
            "explicit decoded u64 words and valid lengths")
    require(type(row_width) is int and 1 <= row_width <= 4096
            and 1 <= len(lengths) <= 64
            and len(z_words) == len(lengths) * row_width, "bounded row matrix")
    require(all(type(n) is int and 1 <= n <= row_width for n in lengths),
            "nonempty bounded valid prefixes")
    limit, total, count = a64_limit(), Fraction(0), 0
    denominator_grid_square = 1 << (2 * GRID_BITS)
    for row, length in enumerate(lengths):
        guard_call(guard)
        square_sum = 0
        for col in range(length):
            if col % 256 == 0:
                guard_call(guard)
            word = z_words[row * row_width + col]
            numerator, denominator = binary64_ratio(word)
            require(abs(numerator) * limit.denominator <= limit.numerator * denominator,
                    "original valid z outside exact A64")
            shift = GRID_BITS - (denominator.bit_length() - 1)
            require(0 <= shift <= GRID_BITS
                    and denominator & (denominator - 1) == 0,
                    "exact binary64 on the 2^-1074 integer grid")
            grid_integer = numerator << shift
            square_sum += grid_integer * grid_integer
            count += 1
        total += Fraction(square_sum, denominator_grid_square * length)
    m2 = total / len(lengths)
    require(0 <= m2 <= limit * limit and count == sum(lengths), "exact M2 aggregate range")
    guard_call(guard)
    return {"M2": m2, "sample_count": len(lengths), "row_width": row_width,
            "valid_coordinates": count, "decoded_valid_words": count,
            "padding_words_excluded": len(z_words) - count,
            "source_quantization": "original binary64, no Q48 approximation",
            "averaging": "mean of per-row valid-prefix means"}


def directed_positive_binary64(value, direction, guard=None):
    """Exact ordinal search for a positive finite IEEE-754 binary64 word.

    Overflow is rejected even for floor; it is not silently capped to maxfinite.
    Floor below minsub is rejected rather than returning forbidden zero.
    """
    target = bounded_fraction(value)
    require(target > 0 and direction in ("ceil", "floor"), "positive directed target")
    maximum = exact_binary64(MAX_FINITE_POSITIVE_WORD)
    minimum = exact_binary64(1)
    require(target <= maximum, "directed target overflow; no saturation fallback")
    if direction == "floor":
        require(target >= minimum, "positive directed floor underflow")
    lower, upper, steps = 1, MAX_FINITE_POSITIVE_WORD, 0
    while lower < upper:
        guard_call(guard)
        steps += 1
        require(steps <= 64, "bounded u64 ordinal search")
        middle = (lower + upper + int(direction == "floor")) // 2
        candidate = exact_binary64(middle)
        if direction == "ceil":
            if candidate >= target:
                upper = middle
            else:
                lower = middle + 1
        elif candidate <= target:
            lower = middle
        else:
            upper = middle - 1
    word, actual = lower, exact_binary64(lower)
    require(1 <= word <= MAX_FINITE_POSITIVE_WORD and actual > 0, "finite positive result")
    if direction == "ceil":
        require(exact_binary64(word - 1) < target <= actual,
                "minimal upward word, including zero lower neighbor")
    else:
        require(actual <= target and (word == MAX_FINITE_POSITIVE_WORD
                                     or target < exact_binary64(word + 1)),
                "maximal downward word")
    guard_call(guard)
    return {"word": word, "bits_hex": format(word, "016x"), "exact": actual,
            "direction": direction, "ordinal_search_iterations": steps}


def machine_step_from_m2(m2, guard=None):
    moment = bounded_fraction(m2)
    require(0 < moment <= a64_limit() ** 2, "positive original-domain M2; no fallback")
    exact_l = (Fraction(2, 3) + Fraction(20, 9) * BETA) * moment
    require(exact_l > 0, "positive analytic smoothness bound")
    upper = directed_positive_binary64(exact_l, "ceil", guard)
    eta = directed_positive_binary64(1 / upper["exact"], "floor", guard)
    require(0 < exact_l <= upper["exact"] and eta["exact"] > 0
            and eta["exact"] * upper["exact"] <= 1, "proved non-enlarged machine step")
    return {"M2": moment, "L_exact": exact_l, "L_up": upper["exact"],
            "eta_down": eta["exact"], "L_up_word": upper["word"],
            "eta_down_word": eta["word"], "L_up_bits_hex": upper["bits_hex"],
            "eta_down_bits_hex": eta["bits_hex"],
            "L_ordinal_search_iterations": upper["ordinal_search_iterations"],
            "eta_ordinal_search_iterations": eta["ordinal_search_iterations"],
            "L_exact_le_L_up": True, "eta_times_L_up_le_one": True,
            "beta_exact": BETA, "actual_autograd_monotonicity_claimed": False}


def derive_train_step(z_words, lengths, guard=None):
    require(type(lengths) in (tuple, list) and len(lengths) == 64
            and len(z_words) == 64 * 4096, "production 64x4096 TRAIN capture")
    moment = exact_train_m2(z_words, lengths, 4096, guard)
    require(moment["valid_coordinates"] == 219723, "fixed original valid-coordinate count")
    return {**moment, **machine_step_from_m2(moment["M2"], guard)}


def packed_y_words(words):
    require(type(words) in (tuple, list) and len(words) == 64, "exactly 64 terminal Y words")
    require(all(type(word) is int and 0 <= word < 1 << 64 for word in words),
            "raw u64 terminal words")
    return b"".join(word.to_bytes(8, "little") for word in words)


def rounded_y_value(image_words, speech_words, guard=None):
    """Q128 enclosure for F of the observed terminal words themselves."""
    require(SQRT_BITS == 128, "frozen Q128 square-root enclosure")
    image_bytes = packed_y_words(image_words)
    speech_bytes = packed_y_words(speech_words)
    values = []
    for i, word in enumerate(tuple(image_words) + tuple(speech_words)):
        if i % 32 == 0:
            guard_call(guard)
        value = exact_binary64(word)
        require(-Fraction(9, 4) <= value <= -Fraction(1, 4), "terminal support")
        values.append(value)
    mean = sum(values, Fraction(0)) / 128
    variance = sum(((value - mean) ** 2 for value in values), Fraction(0)) / 128
    require(0 <= variance <= 1, "support variance bound")
    root_lo, root_hi = sqrt_interval(1 + variance)
    require(1 <= root_lo <= root_hi and root_lo ** 2 <= 1 + variance <= root_hi ** 2,
            "exact square-root enclosure")
    return {"mean": mean, "variance": variance,
            "interval": (mean - BETA * (root_hi - 1), mean - BETA * (root_lo - 1)),
            "terminal_bytes_sha256": hashlib.sha256(image_bytes + speech_bytes).hexdigest()}


def quality_difference(candidate, parent):
    if candidate["terminal_bytes_sha256"] == parent["terminal_bytes_sha256"]:
        return {"interval": (Fraction(0), Fraction(0)), "decision": "UNCHANGED"}
    lo = candidate["interval"][0] - parent["interval"][1]
    hi = candidate["interval"][1] - parent["interval"][0]
    decision = "NONDEGRADING" if lo >= 0 else ("DEGRADING" if hi < 0 else "UNRESOLVED")
    return {"interval": (lo, hi), "decision": decision}


