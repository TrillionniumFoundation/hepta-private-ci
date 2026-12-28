"""Independent alternating-series oracle for the registered two-port host router.

It does not import state_router, its exponential bounds, or its mixer.
All oracle operations are exact rational arithmetic.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache

Q = 16777216
TERMS = 48


@dataclass(frozen=True)
class Probability:
    lower: F
    upper: F
    word: int
    squarings: int


def require(condition, reason):
    if not condition:
        raise ArithmeticError(reason)


@lru_cache(maxsize=256)
def negative_exponential(argument):
    require(type(argument) is F and 0 <= argument <= 8, "oracle_argument")
    reduced, squarings = argument, 0
    while reduced > 1:
        reduced /= 2
        squarings += 1
    term = total = F(1)
    for k in range(1, TERMS+1):
        term *= -reduced/k
        total += term
    lower, upper = total-term*reduced/(TERMS+1), total
    require(0 < lower <= upper <= 1, "alternating_bounds")
    for _ in range(squarings):
        lower, upper = lower*lower, upper*upper
    return lower, upper, squarings


def probability(row, state):
    centered = [F(word, Q)-F(1, 2) for pair in state for word in pair]
    scores = [bias+sum(a*y for a, y in zip(features, centered))
              for bias, features in zip(row.biases, row.features)]
    difference = (scores[0]-scores[1])/row.temperature
    lower, upper, squarings = negative_exponential(abs(difference))
    if difference >= 0:
        low, high = 1/(1+upper), 1/(1+lower)
    else:
        low, high = lower/(1+lower), upper/(1+upper)
    words = [(2*Q*p.numerator+p.denominator)//(2*p.denominator) for p in (low, high)]
    require(words[0] == words[1], "oracle_rounding_unresolved")
    return Probability(low, high, words[0], squarings)


def inspect(version, state, evaluation, epsilon):
    require(len(evaluation.words) == len(evaluation.probabilities) == 4
            and all(len(pair) == 2 for pair in evaluation.words), "oracle_output_shape")
    require(all(type(word) is int and 0 <= word <= Q
                for pair in evaluation.words for word in pair), "oracle_word_domain")
    probabilities = tuple(probability(row, state) for row in version.rows)
    intervals, maximum = [], F(0)
    for index, (row, coefficients, p) in enumerate(zip(
            version.rows, version.coefficients, probabilities)):
        require(evaluation.probabilities[index].word == p.word, "independent_probability_word")
        first, second = state[row.support[0]], state[row.support[1]]
        values = [[], []]
        db, g, rb, da, ra = coefficients
        for weight in (p.lower, p.upper):
            b = (weight*first[0]+(1-weight)*second[0])/Q
            a = (weight*first[1]+(1-weight)*second[1])/Q
            values[0].append((db*b+g*a+rb)/Q)
            values[1].append((da*a+ra)/Q)
        bounds = tuple((min(pair), max(pair)) for pair in values)
        require(all(0 <= low <= high <= 1 for low, high in bounds), "ideal_physical_domain")
        maximum = max(maximum, *(max(abs(F(word, Q)-low), abs(F(word, Q)-high))
                    for word, (low, high) in zip(evaluation.words[index], bounds)))
        intervals.append(bounds)
    require(maximum <= epsilon, "independent_physical_error")
    return dict(probabilities=probabilities, ideal_intervals=tuple(intervals),
                physical_error_upper=maximum, alternating_even_order=TERMS,
                native_FFI_calls=0)


def interval_distance(first, second):
    return max(max(abs(a-d), abs(b-c)) for left, right in zip(first, second)
               for (a, b), (c, d) in zip(left, right))
