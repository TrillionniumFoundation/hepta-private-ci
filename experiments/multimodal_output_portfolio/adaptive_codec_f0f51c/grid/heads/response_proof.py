"""Rational enclosure of the responsive and static optima in check_menu.example."""

import json
from fractions import Fraction as R
from math import factorial
from operator import add, mul


def scalar(x):
    return (R(x), R(x))


def combine(f, a, b):
    values = [f(x, y) for x in a for y in b]
    return min(values), max(values)


def plus(a, b):
    return combine(add, a, b)


def times(a, b):
    return combine(mul, a, b)


def minus(a, b):
    return a[0] - b[1], a[1] - b[0]


def weighted(a, b, p=R(1, 2)):
    return plus(times(a, scalar(p)), times(b, scalar(1 - p)))


def transform(x):
    return times(x, minus(scalar(1), x))


def slope(x):
    return minus(scalar(1), times(scalar(2), x))


def terminal(m):
    # R = m/640. Consecutive alternating sums enclose exp(-m/160).
    if not 0 <= m <= 160:
        raise ValueError("decreasing terms required")
    x = R(-m, 160)
    upper = sum(x**j / factorial(j) for j in range(19))
    lower = upper + x**19 / factorial(19)
    return (1 - upper) / 4, (1 - lower) / 4


def conditional(a, b):
    x = weighted(terminal(a), terminal(19), R(7, 8))
    y = weighted(terminal(b), terminal(19), R(7, 8))
    return weighted(x, y, R(17, 18)), weighted(y, x, R(17, 18))


FREE = terminal(24)
PAID = {
    "voice": conditional(86, 14),
    "text": conditional(14, 126),
    "responsive": conditional(86, 126),
}


def half(name):
    left, right = (weighted(FREE, x) for x in PAID[name])
    h = weighted(transform(left), transform(right))
    rates = {}
    for j, (x, y) in PAID.items():
        interior = weighted(
            times(slope(left), minus(x, FREE)), times(slope(right), minus(y, FREE))
        )
        rates[j] = times(slope(h), interior)
    if rates[name][0] <= 0 or rates[name][0] <= rates["voice"][1]:
        raise ArithmeticError("insufficient separation")
    if name == "responsive" and rates[name][0] <= rates["text"][1]:
        raise ArithmeticError("not the optimal response")
    return transform(h), rates


def scaled(interval):
    a, b = interval
    s = 10**16
    return [int(a * s // 1), int(-(-b * s // 1))]


def proof():
    full, f = half("responsive")
    static, s = half("text")
    if full[0] <= static[1]:
        raise ArithmeticError("strict comparison")
    return {
        "scale": 10**16,
        "stop": scaled(transform(transform(FREE))),
        "full": scaled(full),
        "static": scaled(static),
        "difference": scaled(minus(full, static)),
        "full_slopes": {k: scaled(v) for k, v in f.items()},
        "static_slopes": {k: scaled(v) for k, v in s.items() if k != "responsive"},
    }


if __name__ == "__main__":
    print(json.dumps(proof(), indent=2))
