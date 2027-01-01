"""Exact integer primitives for V2; scalar semantics match frozen V1.
No Fraction/GCD, floating arithmetic, files, model calls or gate queries.
"""
from codec_v2_contract import (
    DIM, MAX_CELLS, RECORD_BYTES, CODEC_RADIUS_CAP, need)


def read_word(work, raw, offset, width):
    need(type(offset) is int and offset >= 0 and width in (4, 8) and
         offset + width <= len(raw), "WORD_BOUNDS")
    return work.op("u32_read" if width == 4 else "u64_read",
                   lambda: int.from_bytes(raw[offset:offset + width], "little"))


def f32_units(work, word):
    def calculate():
        exponent, fraction = (word >> 23) & 255, word & 0x7fffff
        need(exponent != 255, "F32_NONFINITE")
        n = fraction if exponent == 0 else (0x800000 | fraction) << (exponent - 1)
        return -n if word >> 31 else n
    return work.op("f32_decode", calculate)


def f64_units(work, word):
    def calculate():
        exponent, fraction = (word >> 52) & 2047, word & ((1 << 52) - 1)
        need(exponent != 2047, "F64_NONFINITE")
        n = fraction if exponent == 0 else ((1 << 52) | fraction) << (exponent - 1)
        return -n if word >> 63 else n
    return work.op("f64_decode", calculate)


def nearest(work, numerator, denominator):
    need(numerator >= 0 and denominator > 0, "NEAREST_DOMAIN")
    q, r = work.op("nearest_divmod", lambda: divmod(numerator, denominator))
    twice = work.op("nearest_twice_remainder", lambda: r << 1)
    increment = twice > denominator or (twice == denominator and (q & 1) == 1)
    return work.op("nearest_increment", lambda: q + int(increment))


def quantize(work, units):
    def calculate():
        q = nearest(work, abs(units), 1 << 133)
        need(q <= 1 << 24, "Q16_RANGE")
        return -q if units < 0 else q
    return work.op("center_quantization", calculate)


def _rne(work, numerator, denominator):
    need(denominator > 0, "RNE_DENOMINATOR")
    work.bound(numerator)
    work.bound(denominator)
    sign = 0x80000000 if numerator < 0 else 0
    n = abs(numerator)
    overflow = work.op("rne_overflow_threshold",
                       lambda: denominator * ((1 << 128) - (1 << 103)))
    need(n < overflow, "F32_OVERFLOW")
    if n == 0:
        return 0
    scaled126 = work.op("rne_normal_test_shift", lambda: n << 126)
    if scaled126 < denominator:
        scaled149 = work.op("rne_subnormal_shift", lambda: n << 149)
        m = nearest(work, scaled149, denominator)
        need(m <= 1 << 23, "RNE_SUBNORMAL_RANGE")
        return sign | m
    e = n.bit_length() - denominator.bit_length()
    if e >= 0:
        below = n < work.op("rne_exponent_test_shift", lambda: denominator << e)
    else:
        below = work.op("rne_exponent_test_shift", lambda: n << (-e)) < denominator
    if below:
        e -= 1
    shift = e - 23
    if shift >= 0:
        d = work.op("rne_normal_denominator_shift", lambda: denominator << shift)
        m = nearest(work, n, d)
    else:
        num = work.op("rne_normal_numerator_shift", lambda: n << (-shift))
        m = nearest(work, num, denominator)
    if m == 1 << 24:
        m >>= 1
        e += 1
    need(-126 <= e <= 127 and (1 << 23) <= m < (1 << 24), "RNE_NORMAL_RANGE")
    return sign | ((e + 127) << 23) | (m - (1 << 23))


def rne(work, numerator, denominator):
    return work.op("candidate_rne", lambda: _rne(work, numerator, denominator))


def read_record(work, record):
    need(type(record) is bytes and len(record) == RECORD_BYTES, "RECORD_LENGTH")
    hidden, center, norm = [], [], 0
    for j in range(DIM):
        word = read_word(work, record, 4 * j, 4)
        need(((word >> 23) & 255) != 255, "HIDDEN_NONFINITE")
        need((word & 0x7fffffff) <= 0x43800000, "HIDDEN_DOMAIN")
        units = f32_units(work, word)
        hidden.append(units)
        center.append(quantize(work, units))
        square = work.op("norm_square", lambda: units * units)
        norm = work.op("norm_add", lambda: norm + square)
    need(norm > 0, "ZERO_PROTOTYPE")
    delta = [f64_units(work, read_word(work, record, 512 + 8 * r, 8))
             for r in range(3)]
    radius = read_word(work, record, 536, 8)
    need(0 <= radius <= CODEC_RADIUS_CAP, "CODEC_RADIUS_RANGE")
    return hidden, center, norm, delta, radius


def decode_records(work, payload, parent):
    n_cells = len(payload) // RECORD_BYTES
    need(1 <= n_cells <= MAX_CELLS and
         len(payload) == n_cells * RECORD_BYTES, "PAYLOAD_RECORD_COUNT")
    need(type(parent) is bytes and len(parent) == 1536, "PARENT_LENGTH")
    prior = [f32_units(work, read_word(work, parent, 4 * j, 4)) for j in range(384)]
    output = bytearray()
    centers, radii, norms = [], [], []
    for i in range(n_cells):
        h, center, norm, delta, radius = read_record(
            work, payload[i * RECORD_BYTES:(i + 1) * RECORD_BYTES])
        denominator = work.op("norm_scale_shift", lambda: norm << 925)
        for r in range(3):
            for j in range(DIM):
                pterm = work.op("coordinate_multiply",
                               lambda: prior[r * DIM + j] * norm)
                pscaled = work.op("coordinate_scale_shift", lambda: pterm << 776)
                dterm = work.op("coordinate_multiply", lambda: delta[r] * h[j])
                numerator = work.op("coordinate_add", lambda: pscaled + dterm)
                word = rne(work, numerator, denominator)
                output.extend(word.to_bytes(4, "little"))
        centers.append(center)
        radii.append(str(radius))
        norms.append(str(norm))
    need(len(output) == 1536 * n_cells, "FINAL_PATCH_LENGTH")
    return bytes(output), centers, radii, norms
