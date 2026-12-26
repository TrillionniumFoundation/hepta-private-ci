"""Prior worst-case decisions. No evaluation tasks or training labels of donors."""
from fractions import Fraction

N, R = 79, 32
CHOICES = ("L", "LA", "LB", "LAB")
ARMS = ("old_L", "old_LA", "old_H", "H", *CHOICES, "M", "choose", "deny")
RATIOS = ("0", "1/2", "1", "3/2", "2", "3")


def donors(key):
    return int("A" in key)+int("B" in key)


def approved(flags, key):
    return bool(flags & (1 << CHOICES.index(key)))


def bounds(flags, depth, price=1, teacher=1):
    if depth <= 0 or flags >= 16 or min(price, teacher) < 0:
        raise ValueError("registered sizes or fees")
    return {key: price*donors(key)+(0 if approved(flags, key) else teacher*depth)
            for key in CHOICES}


def choose(flags, depth, price=1, teacher=1):
    charge = bounds(flags, depth, price, teacher)
    return min(CHOICES, key=lambda k: (charge[k], donors(k), CHOICES.index(k)))


def plan(flags, order, ratio="1"):
    if len(flags) != R or len(order) != N or set(order) != set(range(R)):
        raise ValueError("preassigned support")
    return [choose(f, order.count(r), Fraction(ratio)) for r, f in enumerate(flags)]
