"""Independent hidden-path and expanded-polynomial evidence reference."""
from fractions import Fraction
from itertools import product
from math import comb


def expanded_integral(successes, failures, lower, upper):
    return sum(((-1)**j*comb(failures, j)
                *(upper**(successes+j+1)-lower**(successes+j+1))/(successes+j+1)
                for j in range(failures+1)), Fraction())


def evidence(history):
    if (type(history) is not tuple or len(history) > 5
            or any(type(y) is not int or y not in (-1, 1) for y in history)):
        raise ValueError("fixed short binary history required")
    if not history:
        return (Fraction(1), Fraction(1)), 2
    values, paths = [Fraction(), Fraction()], 0
    t = len(history)
    for signs in product((-1, 1), repeat=t):
        switches = sum(a != b for a, b in zip(signs, signs[1:]))
        correct = sum(a == b for a, b in zip(signs, history))
        p = 2*expanded_integral(correct, t-correct, Fraction(1, 2), Fraction(1))
        h0 = expanded_integral(switches, t-1-switches, Fraction(), Fraction(1, 2))
        h1 = expanded_integral(switches+1, t-1-switches, Fraction(), Fraction(1, 2))
        values[0] += p*(4*h0-8*h1)/2
        values[1] += p*(8*h1)/2
        paths += 1
    return tuple(values), paths
