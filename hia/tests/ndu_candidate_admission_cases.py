"""Bounded wire cases; domain answers come from verbatim frozen Rust gate blocks."""
import itertools
import random
import struct

MAX = (1 << 64) - 1
LOW, HIGH = -(1 << 63), (1 << 63) - 1


def words(*values):
    return struct.pack('<' + 'Q' * len(values), *(value & MAX for value in values))


def frame(organs, risk, resource, dimensions, hard):
    return (words(1, len(organs), len(risk), len(resource), len(dimensions), hard, 0)
            + words(*organs)
            + b''.join(words(*row) for row in (*risk, *resource))
            + b''.join(words(*row) for row in dimensions))


def cases():
    ceilings = (
        [], [(1, 0, 0)], [(1, 1, 0)], [(0, 0, 0)],
        [(1, 1, 0), (0, 0, 0)], [(0, 0, 0), (1, 1, 0)],
    )
    for organ_bits, risk, resource, dimension_bits, hard in itertools.product(
            itertools.product((0, 1), repeat=2), ceilings, ceilings,
            itertools.product((0, 1), repeat=4), (0, 1)):
        yield frame(organ_bits, risk, resource,
                    [dimension_bits[:2], dimension_bits[2:]], hard)
    # IEEE NaN bit patterns are ordinary signed integers in this FixedQ32 gate.
    values = (LOW, LOW + 1, -1, 0, 1, (1 << 32), HIGH - 1, HIGH,
              0x7ff8000000000001, 0xfff8000000000001 - (1 << 64))
    for value, ceiling, hard in itertools.product(values, (0, 1, 1 << 32, HIGH), (0, 1)):
        yield frame([], [(1, value, ceiling)], [(1, value, ceiling)], [(1, 1)], hard)
    rng = random.Random(0x4e445543414e4449)
    for _ in range(512):
        organs = [rng.randrange(2) for _ in range(rng.randrange(33))]
        tables = []
        for _ in range(2):
            rows = []
            for _ in range(rng.randrange(33)):
                present = rng.randrange(2)
                rows.append((present, rng.randrange(LOW, HIGH + 1) if present else 0,
                             rng.randrange(HIGH + 1)))
            tables.append(rows)
        dimensions = [(rng.randrange(2), rng.randrange(2)) for _ in range(rng.randrange(1, 9))]
        yield frame(organs, tables[0], tables[1], dimensions, rng.randrange(2))
    for hard, missing, exceed in itertools.product((0, 1), (False, True), (False, True)):
        organs = [1] * 32
        risk = [(1, 0, HIGH)] * 32
        resource = [(1, 0, HIGH)] * 32
        dimensions = [(1, 1)] * 8
        if missing:
            dimensions[-1] = (1, 0)
        if exceed:
            risk[-1] = (1, HIGH, HIGH - 1)
            resource[-1] = (1, HIGH, HIGH - 1)
        yield frame(organs, risk, resource, dimensions, hard)

    yield from capacity_cases()


def capacity_cases():
    # Every ordinal, including the final legal row, must retain its original error.
    for kind, count in (("organ", 32), ("risk", 32), ("resource", 32),
                        ("utility", 8), ("uncertainty", 8)):
        for missing in range(count):
            organs = [1] * 32
            risk = [(1, 0, HIGH)] * 32
            resource = [(1, 0, HIGH)] * 32
            dimensions = [(1, 1)] * 8
            if kind == "organ":
                organs[missing] = 0
            elif kind == "risk":
                risk[missing] = (0, 0, HIGH)
            elif kind == "resource":
                resource[missing] = (0, 0, HIGH)
            else:
                dimensions[missing] = (0, 1) if kind == "utility" else (1, 0)
            yield frame(organs, risk, resource, dimensions, 0)
    # All combinations of independent rejection reasons still skip missing axes.
    for hard, risk_exceeds, resource_exceeds in itertools.product((0, 1), repeat=3):
        risk = [(1, LOW, HIGH)] * 32
        resource = [(1, LOW, HIGH)] * 32
        risk[-1] = (1, HIGH, HIGH - risk_exceeds)
        resource[-1] = (1, HIGH, HIGH - resource_exceeds)
        yield frame([1] * 32, risk, resource, [(0, 0)] * 8, hard)
    # An early ceiling exceed skips a later missing row only inside that group.
    for hard, risk_first, resource_first in itertools.product((0, 1), repeat=3):
        risk = [(1, 0, 0)] * 32
        resource = [(1, 0, 0)] * 32
        risk[-1] = resource[-1] = (0, 0, 0)
        if risk_first:
            risk[0] = (1, 1, 0)
        if resource_first:
            resource[0] = (1, 1, 0)
        yield frame([1] * 32, risk, resource, [(0, 0)] * 8, hard)
    for count in (0, 1, 31, 32):
        yield frame([1] * count, [(1, LOW, HIGH)] * count,
                    [(1, HIGH, HIGH)] * count, [(1, 1)] * 8, 0)


def invalid_frames():
    base = frame([1], [(1, 0, 0)], [(1, 0, 0)], [(1, 1)], 0)
    for offset, value in ((0, 0), (0, 2), (8, 33), (16, 33), (24, 33),
                          (32, 0), (32, 9), (40, 2), (48, 1), (56, 2),
                          (64, 2), (80, 1 << 63), (88, 2), (104, MAX),
                          (112, 2), (120, MAX)):
        yield base[:offset] + words(value) + base[offset + 8:]
    for length in range(len(base)):
        yield base[:length]
    for extra in (b'\0', b'\0' * 8):
        yield base + extra
    # ABI validation covers the entire frame before the first domain error.
    early_missing = bytearray(base)
    early_missing[56:64] = words(0)
    early_missing[120:128] = words(2)
    yield bytes(early_missing)
    absent_nonzero = bytearray(base)
    absent_nonzero[64:80] = words(0, 1)
    yield bytes(absent_nonzero)
