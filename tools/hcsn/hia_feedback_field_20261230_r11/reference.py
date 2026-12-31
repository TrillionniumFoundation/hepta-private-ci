"""Independent numerical references; no HIA import or financial oracle."""
from bisect import bisect_right
from fractions import Fraction as F
import hashlib
import math
from numbers import Real
import struct
import sys

S = 2**58
N = 157
HEADER = (int.from_bytes(bytes((72, 67, 70, 66, 81, 53, 56, 1)), "little"),
          1, 58, 157, 16*S, 26456, 0, 0)


def demand(ok, message):
    if not ok:
        raise ValueError(message)


def bits(value):
    return struct.unpack("<Q", struct.pack("<d", value))[0]


def value(word):
    return struct.unpack("<d", struct.pack("<Q", word))[0]


def public_word(x):
    demand(isinstance(x, Real) and not isinstance(x, bool), "A real scalar is required")
    try:
        v = float(x)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Representable finite binary64 input required") from exc
    demand(math.isfinite(v) and v >= 0, "Finite nonnegative input required")
    return bits(v)


class Table:
    def __init__(self, raw, expected_sha):
        demand(isinstance(raw, bytes) and len(raw) == 26456, "Compact table bytes")
        demand(hashlib.sha256(raw).hexdigest() == expected_sha, "Exact expected table")
        demand(struct.unpack_from("<8Q", raw) == HEADER, "Complete table header")
        self.coordinates = struct.unpack_from("<158Q", raw, 64)
        self.endpoints = struct.unpack_from("<158q", raw, 1328)
        all_q = struct.unpack_from("<2983q", raw, 2592)
        self.coefficients = tuple(all_q[19*i:19*i+19] for i in range(N))
        self.raw = raw
        self.sha256 = expected_sha

    def locate(self, x):
        exact_x = F(x)
        scaled = exact_x*S
        argument = scaled.numerator//scaled.denominator
        index = bisect_right(self.coordinates, argument)-1
        demand(0 <= index < N, "Interior leaf")
        left, right = self.coordinates[index:index+2]
        numerator = (argument-left)*S
        s, remainder = divmod(numerator, right-left)
        demand(remainder == 0 and 0 <= s <= S, "Exact local coordinate")
        return index, s, argument


def truncation(numerator):
    return (-1 if numerator < 0 else 1)*(abs(numerator)//S)


def integer_reference(table, word):
    demand(type(word) is int and 0 <= word < 2**64, "Raw u64 input bits")
    x = value(word)
    demand(math.isfinite(x) and x >= 0, "Finite nonnegative raw input")
    if x >= 16:
        result, index, argument = table.endpoints[-1], N, None
    else:
        index, s, argument = table.locate(x)
        coefficients = table.coefficients[index]
        q = coefficients[-1]
        for coefficient in reversed(coefficients[:-1]):
            q = truncation(q*s)+coefficient
        a, b = table.endpoints[index:index+2]
        result = a + truncation((b-a)*s) + truncation(truncation(q*s)*(S-s))
    decoded = float(F(result, S))
    return {"word": bits(decoded), "q58": result, "leaf": index, "argument_q58": argument}


def float_reference(table, word):
    x = value(word)
    demand(math.isfinite(x) and x >= 0, "Finite nonnegative raw input")
    if x >= 16:
        return table.endpoints[-1]/S
    index = bisect_right(table.coordinates, x*S)-1
    left, right = table.coordinates[index:index+2]
    s = (x*S-left)/(right-left)
    coefficients = table.coefficients[index]
    q = coefficients[-1]/S
    for coefficient in reversed(coefficients[:-1]):
        q = q*s+coefficient/S
    a, b = table.endpoints[index:index+2]
    return a/S+(b-a)/S*s+s*(1-s)*q


def original_reference(patches, coordinates, x):
    # Each float is interpreted as its exact saved binary64 value.
    if x >= 16:
        return F(patches[-1]["right_node"]["value"])
    xx = F(x)
    i = bisect_right(coordinates, xx)-1
    demand(0 <= i < N, "Original interior leaf")
    row = patches[i]
    left, right = F(row["left"]), F(row["right"])
    s = (xx-left)/(right-left)
    q = F(0)
    for coefficient in reversed(row["q_coefficients"]):
        q = q*s+F(coefficient)
    a, b = F(row["left_node"]["value"]), F(row["right_node"]["value"])
    return (1-s)*a+s*b+s*(1-s)*q


def fixed_words(table):
    inputs = [16*j/1024 for j in range(1025)]
    for coordinate in table.coordinates:
        point = coordinate/S
        inputs.extend(v for v in (math.nextafter(point, -math.inf), point,
                                   math.nextafter(point, math.inf))
                      if v >= 0 and math.isfinite(v))
    unit = 2.0**-58
    inputs += [-0.0, math.nextafter(0.0, 1.0), math.nextafter(unit, 0.0),
               unit, math.nextafter(unit, math.inf), 17/20, 17.0, sys.float_info.max]
    words = list(dict.fromkeys(bits(x) for x in inputs))
    demand(len(words) <= 1510, "Fixed valid sample budget")
    return words
