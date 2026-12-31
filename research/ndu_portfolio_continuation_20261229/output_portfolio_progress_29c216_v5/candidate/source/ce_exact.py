"""Exact saved-interval arithmetic only. No roots, model, solver or parent import."""
from fractions import Fraction
import re

F = Fraction
MAX_BITS = 8192
MAX_OPS = 50000
COUNTS = {"operations": 0}
GUARD = None


class Rejected(ValueError):
    def __init__(self, code, path):
        self.code, self.path = code, path
        super().__init__(code + ":" + path)


def need(condition, code, path):
    if condition is not True:
        raise Rejected(code, path)


def tick():
    COUNTS["operations"] += 1
    need(COUNTS["operations"] <= MAX_OPS, "ARITHMETIC_BUDGET", "operations")
    if GUARD is not None and COUNTS["operations"] % 64 == 0:
        GUARD()


def fields(value, names, path):
    need(type(value) is dict and set(value) == set(names), "EXACT_FIELDS", path)


def same(left, right):
    if type(left) is not type(right):
        return False
    if type(left) is dict:
        return set(left) == set(right) and all(same(left[k], right[k]) for k in left)
    if type(left) in (list, tuple):
        return len(left) == len(right) and all(same(a, b) for a, b in zip(left, right))
    return type(left) in (str, int, bool, type(None)) and left == right


def equal(left, right, path):
    need(same(left, right), "EXACT_JOIN", path)


def bounded(value):
    tick()
    need(type(value) is F and max(value.numerator.bit_length(), value.denominator.bit_length()) <= MAX_BITS,
         "RATIONAL_BITS", "arithmetic")
    return value


def rational(pair, path):
    need(type(pair) is list and len(pair) == 2 and all(type(x) is str for x in pair),
         "RATIONAL_WORDS", path)
    n, d = pair
    need(len(n) <= 2500 and len(d) <= 2500 and
         re.fullmatch(r"0|-?[1-9][0-9]*", n) is not None and
         re.fullmatch(r"[1-9][0-9]*", d) is not None, "CANONICAL_DECIMAL", path)
    value = bounded(F(int(n), int(d)))
    equal(pair, [str(value.numerator), str(value.denominator)], path + ".reduced")
    return value


def tagged(value, path):
    fields(value, ("q",), path)
    return rational(value["q"], path + ".q")


def pair(value):
    value = bounded(value)
    return [str(value.numerator), str(value.denominator)]


def box(value, path="interval"):
    need(type(value) in (tuple, list) and len(value) == 2 and
         all(type(x) is F for x in value), "INTERVAL_TYPE", path)
    need(value[0] <= value[1], "INTERVAL_ORDER", path)
    return bounded(value[0]), bounded(value[1])


def q4_box(value, path):
    need(type(value) is list and len(value) == 2, "Q4_BOX", path)
    return box(tuple(tagged(x, path + "." + str(i)) for i, x in enumerate(value)), path)


def oracle_box(value, path):
    fields(value, ("lo", "hi"), path)
    return box((rational(value["lo"], path + ".lo"), rational(value["hi"], path + ".hi")), path)


def out(value):
    value = box(value)
    return {"lo": pair(value[0]), "hi": pair(value[1])}


def add(a, b):
    return box((bounded(a[0] + b[0]), bounded(a[1] + b[1])))


def sub(a, b):
    return box((bounded(a[0] - b[1]), bounded(a[1] - b[0])))


def scale(c, a):
    c = bounded(c)
    ends = (bounded(c * a[0]), bounded(c * a[1]))
    return box(ends if c >= 0 else (ends[1], ends[0]))


def meet(*items, path="intersection"):
    need(bool(items), "EMPTY_CERTIFICATE_SET", path)
    low, high = max(x[0] for x in items), min(x[1] for x in items)
    need(low <= high, "EMPTY_CERTIFICATE_INTERSECTION", path)
    return box((low, high), path)


def symmetric(radius):
    radius = bounded(radius)
    need(radius >= 0, "NONNEGATIVE_RADIUS", "radius")
    return -radius, radius


def absolute_upper(interval):
    return bounded(max(abs(interval[0]), abs(interval[1])))


def add_scalar(a, b):
    return bounded(a + b)


def multiply(a, b):
    return bounded(a * b)

