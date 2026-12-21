"""Independent full-batch binomial formulas, without paired-half computation."""
from fractions import Fraction
from math import comb


def direct_value(name, count, size, p):
    k, n = Fraction(count), Fraction(size)
    if name == "affine":
        return k / (n * p)
    if name == "quadratic":
        return 2 * k ** 2 / (n ** 2 * p)
    if name == "cubic":
        return 3 * k ** 3 / (n ** 3 * p)
    if name == "reciprocal":
        return -k * n / (p * (n + k) ** 2)
    if name == "entropic":
        return -k / (p * (n + k))
    raise ValueError("Unknown profile")


def expectation(name, p, level):
    size = 2 ** level
    return sum((Fraction(comb(size, k)) * p ** k * (1 - p) ** (size - k)
                * direct_value(name, k, size, p) for k in range(size + 1)), Fraction(0))


def true_gradient(name, p):
    if name == "affine":
        return Fraction(1)
    if name == "quadratic":
        return 2 * p
    if name == "cubic":
        return 3 * p ** 2
    if name == "reciprocal":
        return -1 / (1 + p) ** 2
    if name == "entropic":
        return -1 / (1 + p)
    raise ValueError("Unknown profile")
