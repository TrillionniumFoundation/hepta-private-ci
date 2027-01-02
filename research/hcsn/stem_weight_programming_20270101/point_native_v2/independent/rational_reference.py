"""Stored-word point reference, independent of HIA source generation."""
from fractions import Fraction
import struct


DENOMINATOR = 1 << 24


def head_bytes(qx, qy):
    if any(type(q) is not int or not 0 < q < DENOMINATOR for q in (qx, qy)):
        raise ValueError("strict dyadic interior required")
    d = DENOMINATOR
    return struct.pack("<10f", (d-qx)/d, qx/d, 0, 0, 0,
                       0, 0, (d-qy)/d, qy/d, 0)


def bounds_panel(protocol):
    boxes = [tuple(row) for row in protocol["fixed_bounds"]]
    state = protocol["random_bounds"]["seed"]
    for _ in range(protocol["random_bounds"]["count"]):
        values = []
        for _ in range(4):
            state = (1664525*state+1013904223) % (1 << 32)
            values.append(state % 32769-16384)
        x0, x1 = sorted(values[:2])
        y0, y1 = sorted(values[2:])
        if x0 == x1:
            if x1 == 16384:
                x0 -= 1
            else:
                x1 += 1
        if y0 == y1:
            if y1 == 16384:
                y0 -= 1
            else:
                y1 += 1
        boxes.append((x0, y0, x1, y1))
    return tuple(boxes)


def expected(point_bytes, bounds):
    if type(point_bytes) is not bytes or len(point_bytes) != 40:
        raise ValueError("ten actual F32 words required")
    if (type(bounds) is not tuple or len(bounds) != 4
            or any(type(x) is not int or not -16384 <= x <= 16384 for x in bounds)):
        raise ValueError("integer bounding box domain")
    x0, y0, x1, y1 = bounds
    if x1 <= x0 or y1 <= y0:
        raise ValueError("positive box required")
    words = struct.unpack("<10f", point_bytes)
    weights = tuple(Fraction.from_float(word) for word in words)
    features = (x0, x1, y0, y1, 1)
    values = tuple(sum((weights[5*i+j]*features[j] for j in range(5)), Fraction())
                   for i in range(2))
    if not x0 < values[0] < x1 or not y0 < values[1] < y1:
        raise ValueError("reference point is not strictly interior")
    floats = tuple(float(value) for value in values)
    if any(Fraction.from_float(word) != value for word, value in zip(floats, values)):
        raise ValueError("binary64 cannot exactly represent stored-word output")
    return dict(point=floats,
                binary64_le=[struct.pack("<d", word).hex() for word in floats],
                fractions=[[v.numerator, v.denominator] for v in values],
                floor=[v.numerator // v.denominator for v in values])


def controls():
    cases = []
    middle = head_bytes(DENOMINATOR//2, DENOMINATOR//2)
    negative = expected(middle, (-1, 0, 0, 1))
    if negative["point"] != (-.5, .5) or negative["floor"] != [-1, 0]:
        raise ValueError("negative mathematical floor control")
    cases.append("negative_floor")
    centered = expected(middle, (-16384, -16384, 16384, 16384))
    if centered["binary64_le"] != ["0000000000000000"] * 2:
        raise ValueError("exact cancellation control")
    cases.append("exact_positive_zero")
    edge = expected(head_bytes(1, DENOMINATOR-1), (0, 0, 1, 1))
    if edge["fractions"] != [[1, DENOMINATOR], [DENOMINATOR-1, DENOMINATOR]]:
        raise ValueError("extreme stored fraction control")
    cases.append("extreme_weights")
    for invalid in ((False, 0, 1, 1), (0, 0, 0, 1), (0, 0, 16385, 1)):
        try:
            expected(middle, invalid)
        except ValueError:
            cases.append("invalid_domain")
        else:
            raise ValueError("invalid domain accepted")
    return cases
