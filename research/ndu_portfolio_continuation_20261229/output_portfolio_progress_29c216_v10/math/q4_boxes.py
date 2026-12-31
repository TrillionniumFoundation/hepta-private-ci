"""Exact outward boxes; no graph is constructed or evaluated on import.

The caller owns an admitted gplus_kernel.KernelBudget and the work clock.
Interval intersections use independently proved mathematical domains; they
are enclosures, never clipping of the objective or of its derivatives.
"""
from fractions import Fraction
import json
from gplus_kernel import KernelBudget

F = Fraction
ZERO = F(0)
ONE = F(1)
BITS = 8192


def need(ok, message):
    if ok is not True:
        raise ValueError(message)


def scalar(x):
    need(type(x) is F and max(abs(x.numerator).bit_length(),
                             x.denominator.bit_length()) <= BITS,
         "Bounded exact Fraction, never bool/float")
    return x


def box(x):
    need(type(x) is tuple and len(x) == 2, "An exact pair of endpoints")
    scalar(x[0]); scalar(x[1])
    need(x[0] <= x[1], "Nonempty outward interval")
    return x


def point(x):
    return (scalar(x), x)


def add(x, y):
    box(x); box(y)
    return box((x[0] + y[0], x[1] + y[1]))


def neg(x):
    box(x)
    return (-x[1], -x[0])


def sub(x, y):
    return add(x, neg(y))


def mul(x, y):
    box(x); box(y)
    ends = tuple(a * b for a in x for b in y)
    return box((min(ends), max(ends)))


def scale(c, x):
    return mul(point(c), x)


def square(x):
    box(x)
    lo = ZERO if x[0] <= ZERO <= x[1] else min(x[0] * x[0], x[1] * x[1])
    return box((lo, max(x[0] * x[0], x[1] * x[1])))


def reciprocal(x):
    box(x)
    need(x[0] > ZERO, "Only strictly positive inverse boxes")
    return box((ONE / x[1], ONE / x[0]))


def divide(x, y):
    return mul(x, reciprocal(y))


def total(xs):
    result = point(ZERO)
    for x in xs:
        result = add(result, x)
    return result


def intersect(x, domain):
    box(x); box(domain)
    return box((max(x[0], domain[0]), min(x[1], domain[1])))


def sqrt_box(x, budget, label):
    box(x)
    need(type(budget) is KernelBudget and x[0] >= ZERO and type(label) is str,
         "Explicit admitted root budget and nonnegative operand")
    left, lo, _ = budget.sqrt_q96(x[0])
    right, _, hi = budget.sqrt_q96(x[1])
    value = box((lo, hi))
    return value, {"label": label, "operand": x,
                   "lower_root": left, "upper_root": right, "value": value}


def from_kernel_interval(record):
    def read(q):
        need(type(q) is list and len(q) == 2 and all(type(t) is str for t in q),
             "Retained parent rational word")
        x = F(int(q[0]), int(q[1]))
        need([str(x.numerator), str(x.denominator)] == q, "Canonical word")
        return scalar(x)
    return box((read(record["lower"]), read(record["upper"])))


def to_wire(value):
    """Explicit Fraction tags; retained parent kernel records stay unchanged."""
    if type(value) is F:
        scalar(value)
        return {"q": [str(value.numerator), str(value.denominator)]}
    if value is None or type(value) in (str, bool):
        return value
    if type(value) is int:
        need(-(1 << 31) <= value < (1 << 31), "Small metadata integer")
        return value
    if type(value) in (list, tuple):
        return [to_wire(x) for x in value]
    if type(value) is dict:
        need(all(type(k) is str for k in value), "String object keys")
        return {k: to_wire(v) for k, v in value.items()}
    raise TypeError("Unsupported result type, never float/default=str")


def canonical_bytes(value, cap):
    need(type(cap) is int and 1 <= cap <= (64 << 20), "Explicit bounded wire cap")
    raw = (json.dumps(to_wire(value), sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
    need(len(raw) <= cap, "Complete wire exceeds cap; never truncate")
    return raw
