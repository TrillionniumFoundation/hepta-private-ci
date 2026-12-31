"""Saved-only exact arithmetic. No producer import and no root construction."""
from fractions import Fraction
import asr_exact as E

F = Fraction
Z = F(0)
O = F(1)


def need(ok, code, path):
    E.need(ok, code, path, "Independent complete saved relation")


def fields(x, keys, path):
    E.fields(x, keys, path)


def unpack(x, path="$"):
    if type(x) is dict:
        if set(x) == {"q"}:
            return E.rational(x["q"], path)
        return {k: unpack(v, path + "." + k) for k, v in x.items()}
    if type(x) is list:
        return [unpack(v, path + "[]") for v in x]
    need(x is None or type(x) in (str, int, bool), "WIRE_TYPE", path)
    return x


def pack(x):
    if type(x) is F:
        return {"q": E.wire(x, "result")}
    if type(x) in (tuple, list):
        return [pack(v) for v in x]
    if type(x) is dict:
        need(all(type(k) is str for k in x), "RESULT_KEYS", "result")
        return {k: pack(v) for k, v in x.items()}
    need(x is None or type(x) in (str, int, bool), "RESULT_TYPE", "result")
    return x


def same(x, y):
    if type(x) in (list, tuple) and type(y) in (list, tuple):
        return len(x) == len(y) and all(same(a, b) for a, b in zip(x, y))
    if type(x) is not type(y):
        return False
    if type(x) is dict:
        return set(x) == set(y) and all(same(x[k], y[k]) for k in x)
    return type(x) in (F, str, int, bool, type(None)) and x == y


def equal(x, y, path):
    need(same(x, y), "EXACT_SAVED_JOIN", path)


def bounded(x):
    return E.bounded(x, "interval")


def box(x):
    need(type(x) in (list, tuple) and len(x) == 2, "BOX_SHAPE", "interval")
    a, b = bounded(x[0]), bounded(x[1])
    need(a <= b, "BOX_ORDER", "interval")
    return (a, b)


def pt(x):
    return (bounded(x), x)


def plus(x, y):
    a, b = box(x); c, d = box(y)
    return box((a + c, b + d))


def minus(x, y):
    a, b = box(x); c, d = box(y)
    return box((a - d, b - c))


def product(x, y):
    a, b = box(x); c, d = box(y)
    # Independent sign split rather than the producer's four-element loop.
    if a >= 0:
        if c >= 0: lo, hi = a * c, b * d
        elif d <= 0: lo, hi = b * c, a * d
        else: lo, hi = b * c, b * d
    elif b <= 0:
        if c >= 0: lo, hi = a * d, b * c
        elif d <= 0: lo, hi = b * d, a * c
        else: lo, hi = a * d, a * c
    else:
        if c >= 0: lo, hi = a * d, b * d
        elif d <= 0: lo, hi = b * c, a * c
        else: lo, hi = min(a * d, b * c), max(a * c, b * d)
    return box((lo, hi))


def scale(c, x):
    return product(pt(c), x)


def square(x):
    a, b = box(x)
    if a >= 0: return box((a * a, b * b))
    if b <= 0: return box((b * b, a * a))
    return box((Z, max(a * a, b * b)))


def ratio(x, y):
    c, d = box(y)
    need(c > 0, "POSITIVE_DENOMINATOR", "interval")
    return product(x, (O / d, O / c))


def total(xs):
    result = pt(Z)
    for x in xs: result = plus(result, x)
    return result


def meet(x, y):
    a, b = box(x); c, d = box(y)
    return box((max(a, c), min(b, d)))


def root_saved(record, operand, label, path):
    fields(record, ("label", "operand", "lower_root", "upper_root", "value"), path)
    equal(record["label"], label, path + ".label")
    equal(record["operand"], operand, path + ".operand")
    lower = E.square_witness(record["lower_root"], operand[0], path + ".left")
    upper = E.square_witness(record["upper_root"], operand[1], path + ".right")
    value = (lower[0], upper[1])
    equal(record["value"], value, path + ".value")
    return value
