"""Independent hidden-path enumeration and signed power integration oracle."""
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from math import comb


@lru_cache(maxsize=4096)
def integrate_power_product(successes, failures, upper, side, extra_power):
    lower, higher = (F(1, 2), F(1)) if upper else (F(), F(1, 2))
    constant, linear = ((F(4), F(-4)) if side == 0 else (F(-2), F(4))) if upper else ((F(2), F(-4)) if side == 0 else (F(), F(4)))
    total = F()
    for k in range(failures + 1):
        power = successes + extra_power + k
        total += (-1) ** k * comb(failures, k) * (
            constant * (higher ** (power + 1) - lower ** (power + 1)) / (power + 1)
            + linear * (higher ** (power + 2) - lower ** (power + 2)) / (power + 2))
    return total / (higher - lower)


def enumerate_component_statistics(history):
    if type(history) is not tuple or len(history) > 6:
        raise ValueError("bounded oracle history required")
    if any(type(y) is not int or y not in (-1, 1) for y in history):
        raise ValueError("exact binary history required")
    keys = ("evidence", "sign", "p", "h", "ph", "p_sign", "h_sign", "ph_sign")
    result = [{key: F() for key in keys} for _ in range(4)]
    path_visits = 0
    for hidden in product((-1, 1), repeat=max(1, len(history))):
        path_visits += 1
        correct = sum(x == y for x, y in zip(hidden, history))
        switches = sum(a != b for a, b in zip(hidden, hidden[1:]))
        for index, (a, b) in enumerate(((0, 0), (0, 1), (1, 0), (1, 1))):
            p0 = integrate_power_product(correct, len(history) - correct, True, a, 0)
            p1 = integrate_power_product(correct, len(history) - correct, True, a, 1)
            h0 = integrate_power_product(switches, max(0, len(history) - 1) - switches, False, b, 0)
            h1 = integrate_power_product(switches, max(0, len(history) - 1) - switches, False, b, 1)
            z, pm, hm, ph = p0 * h0 / 2, p1 * h0 / 2, p0 * h1 / 2, p1 * h1 / 2
            values = (z, hidden[-1] * z, pm, hm, ph, hidden[-1] * pm, hidden[-1] * hm, hidden[-1] * ph)
            for key, value in zip(keys, values):
                result[index][key] += value
    return tuple(result), path_visits
