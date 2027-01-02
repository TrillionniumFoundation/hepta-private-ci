"""Independent integer/Fraction word arithmetic and content-only migration oracle.

This module does not execute HIA, allocate a live model, or authenticate a frame.
The numerical entry is deliberately not invoked by source-generation checks.
"""

from fractions import Fraction
import struct

import abi

F = Fraction


class Rejected(ValueError):
    def __init__(self, code, reason):
        super().__init__(reason)
        self.code = code


def value(word):
    if type(word) is not int or not 0 < word < 0x7FF0000000000000:
        raise ValueError("positive finite normal word required")
    exponent, fraction = word >> 52, word & ((1 << 52) - 1)
    if exponent == 0:
        raise ValueError("subnormal word outside this reference")
    mantissa, shift = (1 << 52) | fraction, exponent - 1075
    return F(mantissa << shift) if shift >= 0 else F(mantissa, 1 << -shift)


def rne(number):
    if type(number) is not F or number <= 0:
        raise ValueError("positive exact rational required")
    numerator, denominator = number.numerator, number.denominator
    if max(numerator.bit_length(), denominator.bit_length()) > 8192:
        raise ValueError("bounded exact arithmetic required")
    exponent = numerator.bit_length() - denominator.bit_length()
    unit = F(1 << exponent) if exponent >= 0 else F(1, 1 << -exponent)
    if number < unit:
        exponent -= 1
    if not -1022 <= exponent <= 1023:
        raise ValueError("normal result required")
    shift = 52 - exponent
    if shift >= 0:
        numerator <<= shift
    else:
        denominator <<= -shift
    mantissa, remainder = divmod(numerator, denominator)
    mantissa += int(remainder * 2 > denominator
                    or (remainder * 2 == denominator and mantissa & 1))
    if mantissa == 1 << 53:
        mantissa >>= 1
        exponent += 1
    if exponent > 1023:
        raise ValueError("overflow")
    return ((exponent + 1023) << 52) | (mantissa - (1 << 52))


def add(left, right):
    return rne(value(left) + value(right))


def multiply(left, right):
    return rne(value(left) * value(right))


def divide(left, right):
    return rne(value(left) / value(right))


def pairwise(words):
    level = list(words)
    if not 1 <= len(level) <= abi.MASSES:
        raise ValueError("pairwise bound")
    while len(level) > 1:
        level = [add(level[i], level[i + 1]) if i + 1 < len(level) else level[i]
                 for i in range(0, len(level), 2)]
    return level[0]


def u64(data, offset):
    return struct.unpack_from("<Q", data, offset)[0]


def put(data, offset, number):
    struct.pack_into("<Q", data, offset, number)


def reject_if(condition, code, reason):
    if condition:
        raise Rejected(code, reason)


def model_rows(model):
    bad = abi.ABI_BAD_STRUCTURE
    reject_if(type(model) is not bytes or len(model) != abi.MODEL_BYTES,
              bad, "model length")
    reject_if(model[:8] != abi.MODEL_MAGIC
              or tuple(u64(model, x) for x in (8, 16, 24)) != (1, 33, 64),
              bad, "model layout")
    reject_if(any(model[x:x + 32] == bytes(32) for x in (32, 64, 96)),
              bad, "missing opaque identity")
    rows = tuple(struct.unpack_from("<33Q", model, offset)
                 for offset in (128, 392, 656, 920, 1184, 1448))
    ranges = ((0x3FE0000000000001, 0x3FEFFC0000000000),
              (0x3F40000000000000, 0x3FDFFFFFFFFFFFFF),
              (0x3F40000000000000, 0x3FDFFFFFFFFFFFFF),
              (0x3FE0000000000000, 0x3FEFFC0000000000),
              (0x3EB0000000000000, abi.ONE),
              (0x3EB0000000000000, abi.ONE))
    reject_if(any(not low <= word <= high
                  for row, (low, high) in zip(rows, ranges, strict=True)
                  for word in row), bad, "model numeric domain")
    reject_if(any(rne(1 - value(word)) != complement
                  for a, b in ((rows[0], rows[1]), (rows[2], rows[3]))
                  for word, complement in zip(a, b, strict=True)),
              bad, "model complement")
    return rows


def rounded_products(rows):
    return tuple(multiply(p, h) for p in rows[4] for h in rows[5])


def prepare(source):
    bad = abi.ABI_BAD_STRUCTURE
    reject_if(type(source) is not bytes or len(source) != abi.INPUT_BYTES,
              bad, "input length")
    reject_if(source[:8] != abi.INPUT_MAGIC or u64(source, 8) != 1
              or u64(source, 32) != 1 or any(u64(source, x) for x in (40, 48, 56)),
              bad, "input header")
    old = source[abi.OLD_MODEL_OFFSET:abi.NEW_MODEL_OFFSET]
    new = source[abi.NEW_MODEL_OFFSET:abi.OLD_FRAME_OFFSET]
    frame = source[abi.OLD_FRAME_OFFSET:]
    old_rows, new_rows = model_rows(old), model_rows(new)
    reject_if(frame[:8] != abi.FRAME_MAGIC
              or tuple(u64(frame, x) for x in (8, 24, 120, 152)) != (1, 64, 1, 0),
              bad, "frame header")
    cursor, history = u64(frame, 16), u64(frame, 64)
    reject_if(cursor > 64 or (cursor < 64 and history >> cursor)
              or u64(frame, 80) != cursor, bad, "cursor/history/sequence")
    reject_if(frame[32:64] != old[32:64] or old[128:1184] != new[128:1184]
              or u64(source, 24) <= u64(frame, 72)
              or (old != new and old[32:64] == new[32:64]),
              abi.ABI_BAD_COMPATIBILITY, "model/generation binding")
    floor = (959 - 14 * cursor) << 52
    masses = struct.unpack_from("<2178Q", frame, 160)
    reject_if(any(not floor <= mass <= abi.ONE for mass in masses)
              or any(not abi.MIN_NORMAL <= u64(frame, x) <= abi.METADATA_HIGH
                     for x in (128, 136))
              or not abi.PRIOR_LOW <= u64(frame, 144) <= abi.PRIOR_HIGH,
              abi.ABI_BAD_NUMERIC, "frame numeric domain")
    reject_if(cursor == 0 and (u64(frame, 128), u64(frame, 136))
              != (abi.ONE, abi.HALF), bad, "seed metadata")
    reject_if(not abi.SUM_LOW <= pairwise(masses) <= abi.SUM_HIGH,
              abi.ABI_BAD_NUMERIC, "old mass sum")
    old_products, new_products = rounded_products(old_rows), rounded_products(new_rows)
    old_prior, new_prior = pairwise(old_products), pairwise(new_products)
    reject_if(old_prior != u64(frame, 144)
              or not abi.PRIOR_LOW <= new_prior <= abi.PRIOR_HIGH,
              abi.ABI_BAD_COMPATIBILITY, "prior sum binding")
    ratios = tuple(divide(new_value, old_value)
                   for old_value, new_value in zip(old_products, new_products, strict=True))
    reject_if(any(not abi.QUARTER <= ratio <= abi.FOUR for ratio in ratios),
              abi.ABI_BAD_NUMERIC, "final rounded ratio outside profile")
    return old_rows, frame, masses, ratios, new_prior, new


def likelihoods(rows, cursor, history):
    if cursor == 0:
        raise ValueError("seed has no last likelihood")
    y = (history >> (cursor - 1)) & 1
    positive = tuple(rows[1][i // 33] for i in range(1089))
    positive += tuple(rows[0][i // 33] for i in range(1089))
    negative = tuple(rows[0][i // 33] for i in range(1089))
    negative += tuple(rows[1][i // 33] for i in range(1089))
    return positive, positive if y else negative


def migrate_words(source):
    rows, frame, masses, ratios, new_prior, new_model = prepare(source)
    cursor = u64(frame, 16)
    tau = tuple(multiply(mass, ratios[i % 1089]) for i, mass in enumerate(masses))
    total = pairwise(tau)
    reject_if(not abi.MIN_NORMAL <= total < abi.EIGHT,
              abi.ABI_BAD_NUMERIC, "weighted mass sum")
    if cursor == 0:
        conditional, predictive = abi.ONE, abi.HALF
    else:
        positive, likelihood = likelihoods(rows, cursor, u64(frame, 64))
        denominator = pairwise(divide(mass, ly) for mass, ly
                               in zip(tau, likelihood, strict=True))
        numerator = pairwise(divide(multiply(mass, lp), ly)
                             for mass, lp, ly in zip(tau, positive, likelihood, strict=True))
        conditional, predictive = divide(total, denominator), divide(numerator, denominator)
    reject_if(any(not abi.MIN_NORMAL <= word <= abi.METADATA_HIGH
                  for word in (conditional, predictive)),
              abi.ABI_BAD_NUMERIC, "new metadata numeric domain")
    normalized = tuple(divide(mass, total) for mass in tau)
    floor = (959 - 14 * cursor) << 52
    reject_if(any(not floor <= mass <= abi.ONE for mass in normalized)
              or not abi.SUM_LOW <= pairwise(normalized) <= abi.SUM_HIGH,
              abi.ABI_BAD_NUMERIC, "new masses violate original codec")
    result = bytearray(frame)
    result[32:64] = new_model[32:64]
    for offset, word in ((72, u64(source, 24)), (128, conditional),
                         (136, predictive), (144, new_prior)):
        put(result, offset, word)
    struct.pack_into("<2178Q", result, 160, *normalized)
    header = struct.pack("<8s7Q", abi.OUTPUT_MAGIC, 1, u64(source, 16),
                         u64(frame, 72), u64(source, 24), cursor, 1, 1)
    return header + bytes(result)


def exact_raw_lift(source):
    """Exact input-word oracle, not the unrounded prior's historical posterior."""
    rows, frame, masses, ratios, _, _ = prepare(source)
    cursor = u64(frame, 16)
    if cursor == 0:
        return F(1), F(1, 2)
    positive, likelihood = likelihoods(rows, cursor, u64(frame, 64))
    tau = tuple(value(mass) * value(ratios[i % 1089])
                for i, mass in enumerate(masses))
    scale = tuple(F(1) if cursor == 1 else value(rows[2][i % 33]) + value(rows[3][i % 33])
                  for i in range(1089))
    denominator = sum((mass / (value(ly) * scale[i % 1089])
                       for i, (mass, ly) in enumerate(zip(tau, likelihood, strict=True))), F(0))
    numerator = sum((mass * value(lp) / value(ly)
                     for mass, lp, ly in zip(tau, positive, likelihood, strict=True)), F(0))
    return sum(tau, F(0)) / denominator, numerator / denominator
