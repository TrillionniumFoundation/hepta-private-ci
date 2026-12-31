"""Fixed binary32 bit-pattern coverage; expected values come only from Rust."""
import struct


ORIGINAL_WORDS = (
    0x00000000, 0x33800000, 0x3E800000, 0x3EFFFFFF, 0x3F000000,
    0x3F000001, 0x3F7FFFFF, 0x3F800000, 0x3FFFFFFF, 0x40000000,
    0x407FFFFF, 0x40800000, 0x40FFFFFF, 0x41000000,
    0x33000000, 0x33C00000, 0x34200000, 0x34600000, 0x34900000,
    0x32FFFFFF, 0x33000001, 0x33BFFFFF, 0x33C00001, 0x341FFFFF,
    0x34200001, 0x345FFFFF, 0x34600001,
    0x00000001, 0x00400000, 0x007FFFFF, 0x00800000, 0x32800000,
    0x41000001, 0x41100000, 0x7F7FFFFF,
    0x7F800000, 0x7F800001, 0x7FC00000, 0x7FFFFFFF,
)


def cases():
    rows = {}

    def add(group, values):
        for value in values:
            for sign in (0, 0x80000000):
                rows.setdefault(value | sign, group)

    add("original", ORIGINAL_WORDS)
    fractions = {0, 1, 2, 3, 0x3FFFFF, 0x400000, 0x400001,
                 0x7FFFFD, 0x7FFFFE, 0x7FFFFF}
    fractions.update((1 << bit) + delta for bit in range(23)
                     for delta in (-1, 0, 1) if 0 <= (1 << bit) + delta < 1 << 23)
    fractions.update(index * 0x7FFFFF // 255 for index in range(256))
    for exponent in range(256):
        add("exponent-fraction", ((exponent << 23) | fraction
                                  for fraction in sorted(fractions)))
    for exponent in range(101, 126):
        shift = 126 - exponent
        first, last = (1 << 23) >> shift, ((1 << 24) - 1) >> shift
        quotients = {first, first + 1, first + 2, last - 2, last - 1, last}
        quotients.update(first + index * (last - first) // 511 for index in range(512))
        mantissas = {((quotient << shift) + (1 << (shift - 1)) + delta)
                     for quotient in quotients for delta in (-1, 0, 1)}
        add("ties-and-neighbors", ((exponent << 23) | (mantissa - (1 << 23))
                                   for mantissa in sorted(mantissas)
                                   if 1 << 23 <= mantissa < 1 << 24))
    add("range-neighbors", range(0x41000000 - 512, 0x41000000 + 513))
    state = 0x49FF01
    for _ in range(65536):
        state = (1664525 * state + 1013904223) & 0xFFFFFFFF
        rows.setdefault(state, "deterministic-full-bits")
    return list(rows.items())


def request(bits):
    return struct.pack("<QQ", 1, bits)


def malformed():
    frame = request(0x3F800000)
    for length in range(len(frame)):
        yield f"short-{length}", frame[:length]
    for length in (1, 8, 33):
        yield f"long-{length}", frame + bytes(length)
    for schema in (0, 2, 0xFFFFFFFFFFFFFFFF):
        yield f"schema-{schema}", struct.pack("<QQ", schema, 0x3F800000)
    for bits in (1 << 32, (1 << 32) | 0x7FC00000, 0xFFFFFFFFFFFFFFFF):
        yield f"wide-word-{bits}", struct.pack("<QQ", 1, bits)
