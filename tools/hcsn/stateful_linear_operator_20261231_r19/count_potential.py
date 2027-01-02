"""Form count-potential costs exactly from declared binary64 scalar values.

Integer history and future counts are multiplied before output rounding.
Exact cost preparation does not make physical probabilities exact.
"""

from fractions import Fraction
import math
import sys

ZERO = Fraction(0)


def binary_fraction(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("finite binary64 scalar required")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("finite binary64 scalar required")
    return Fraction(value)


def output_real(value):
    result = float(value)
    if not math.isfinite(result) or (value != 0 and result == 0):
        raise ArithmeticError("nonzero exact cost quantity is not representable")
    return result


def weighted_exact(values, weights):
    values, weights = list(values), list(weights)
    if len(values) != len(weights):
        raise ValueError("weighted cost lengths differ")
    if not all(isinstance(value, Fraction) for value in values):
        raise ValueError("exact prepared cost values required")
    return output_real(sum((value*binary_fraction(weight)
                           for value, weight in zip(values, weights)), ZERO))


class CountPotential:
    def __init__(self, hit_costs, pairs, prior, temperature, *, history_increments=None):
        if not 1 <= len(prior) <= 128 or len(hit_costs) != len(prior):
            raise ValueError("bounded matching potential dimensions required")
        if any(type(n) is not int or not 0 <= n <= 64 for n in prior):
            raise ValueError("bounded integer history required")
        if history_increments is not None:
            if len(history_increments) != len(prior) or any(
                    type(n) is not int or not 0 <= n <= 8 for n in history_increments):
                raise ValueError("one bounded reachable history increment per cell required")
            prior = [n + increment for n, increment in zip(prior, history_increments)]
        self.temperature = binary_fraction(temperature)
        if self.temperature < Fraction(sys.float_info.min):
            raise ValueError("positive normal temperature required")
        self.prior = tuple(prior)
        self.linear = tuple(binary_fraction(value) for value in hit_costs)
        if len(pairs) > len(prior)*(len(prior)-1)//2:
            raise ValueError("too many pairs")
        prepared, edge, shifted, previous = [], {}, list(self.linear), (-1, -1)
        for i, j, value in pairs:
            if (type(i) is not int or type(j) is not int or not 0 <= i < j < len(prior)
                    or (i, j) <= previous):
                raise ValueError("unique ordered pair indices required")
            coefficient = binary_fraction(value)
            prepared.append((i, j, coefficient))
            edge[i, j] = edge[j, i] = coefficient
            shifted[i] += coefficient*prior[j]
            shifted[j] += coefficient*prior[i]
            previous = (i, j)
        self.pairs, self.edge, self.shifted = tuple(prepared), edge, tuple(shifted)

    def delta(self, counts):
        if len(counts) != len(self.prior) or any(type(n) is not int or not 0 <= n <= 8 for n in counts):
            raise ValueError("bounded integer future counts required")
        return (sum((fee*n for fee, n in zip(self.shifted, counts)), ZERO)
                +sum((fee*counts[i]*counts[j] for i, j, fee in self.pairs), ZERO))

    def effective_hit(self, index, others):
        return self.shifted[index]+sum((fee*others[j if i == index else i]
            for i, j, fee in self.pairs if i == index or j == index), ZERO)

    def ratio(self, value):
        return output_real(value/self.temperature)

    def admit_span(self, lower, upper):
        if lower > upper or upper-lower > 512*self.temperature:
            raise ValueError("complete cost-over-temperature span exceeds 512")
        return self.ratio(upper-lower)

    def expected_from_moments(self, means, edge_products):
        if len(means) != len(self.prior) or len(edge_products) != len(self.pairs):
            raise ValueError("potential moment dimensions differ")
        return weighted_exact(list(self.shifted)+[fee for _, _, fee in self.pairs],
                              list(means)+list(edge_products))
