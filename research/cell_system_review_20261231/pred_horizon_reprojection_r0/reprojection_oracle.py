"""Independent finite path counting and signed-polynomial integration."""
from fractions import Fraction
from functools import lru_cache
from itertools import product
from math import comb


@lru_cache(maxsize=8192)
def expansion_integral(successes, failures, upper):
    left, right = (Fraction(1, 2), Fraction(1)) if upper else (Fraction(), Fraction(1, 2))
    return 2 * sum((Fraction((-1) ** j * comb(failures, j), successes + j + 1)
                    * (right ** (successes + j + 1) - left ** (successes + j + 1))
                    for j in range(failures + 1)), Fraction())


def explicit_counts(history):
    if not history:
        return ((-1, 0, 0, 1), (1, 0, 0, 1)), 0
    counts, paths = {}, 0
    for hidden in product((-1, 1), repeat=len(history)):
        switches = sum(a != b for a, b in zip(hidden, hidden[1:]))
        correct = sum(a == b for a, b in zip(hidden, history))
        key = hidden[-1], switches, correct
        counts[key] = counts.get(key, 0) + 1
        paths += 1
    return tuple((*key, value) for key, value in sorted(counts.items())), paths


def independent_likelihood(history):
    rows, _ = explicit_counts(history)
    t = len(history)
    return sum((Fraction(n, 2) * expansion_integral(c, t - c, True)
                * expansion_integral(r, max(0, t - 1) - r, False)
                for _, r, c, n in rows), Fraction())


def fixed_parameter_filter(history, p, h):
    minus = plus = Fraction(1, 2)
    for index, observation in enumerate(history):
        if index:
            minus, plus = minus * (1 - h) + plus * h, plus * (1 - h) + minus * h
        minus *= p if observation == -1 else 1 - p
        plus *= p if observation == 1 else 1 - p
    return minus, plus


def evaluate_counts(state, p, h):
    output = {-1: Fraction(), 1: Fraction()}
    for z, r, c, n in state.rows:
        output[z] += (Fraction(n, 2) * p ** c * (1 - p) ** (state.cursor - c)
                      * h ** r * (1 - h) ** (max(0, state.cursor - 1) - r))
    return output[-1], output[1]
