"""Independent exact-rational specification of the declared stopped update."""

from fractions import Fraction

Q = 1 << 24


def floor_fraction(value):
    return value.numerator // value.denominator


def encode_observation(value):
    value = Fraction(value)
    if not -1 <= value <= 1:
        raise ValueError("observation outside the preregistered utility range")
    return floor_fraction(Q * value) + Q


def encode_requirement(value):
    value = Fraction(value)
    if not -1 <= value <= 1:
        raise ValueError("requirement outside [-1,1]")
    return -floor_fraction(-Q * value) + Q


def update(words):
    if len(words) != 8 or any(type(x) is not int or not 0 <= x < 1 << 64 for x in words):
        raise ValueError("eight u64 input words required")
    version, n, wealth, k, threshold, observation, reserved0, reserved1 = words
    if version != 1 or not 0 <= n < 4096 or not 2 <= k <= 4096:
        raise ValueError("schema, count or threshold multiplier")
    if not 0 <= wealth < k * Q or n == 0 and wealth != Q:
        raise ValueError("wealth, initial state or already stopped")
    if not 0 <= threshold <= 2 * Q or not 0 <= observation <= 2 * Q:
        raise ValueError("bounded utility or requirement")
    if reserved0 != 0 or reserved1 != 0:
        raise ValueError("reserved words")
    exact_factor = 1 + Fraction(observation - threshold, 4 * Q)
    factor_q = floor_fraction(Q * exact_factor)
    after = floor_fraction(Fraction(wealth * factor_q, Q))
    reached = int(after >= k * Q)
    return [1, n + 1, min(after, k * Q), reached]


def exact_unrounded_factor(words):
    return 1 + Fraction(words[5] - words[4], 4 * Q)
