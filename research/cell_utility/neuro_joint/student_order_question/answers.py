"""Exact outcome masses for same-option unanimity, including early stop and refusal."""
from collections import defaultdict
from fractions import Fraction as F
from functools import cache

from .bound import check, s

CHANNELS = ("truth", "independent", "persistent", "worst_option")


@cache
def distribution(n, correct, depth, noise, adverse):
    check(2 <= n <= 4 and correct in range(n) and depth in (1, 2, 3))
    check(noise in CHANNELS and adverse in range(n) and adverse != correct)
    probabilities = {}
    p, q, reject = s.FIRST
    if noise == "truth":
        probabilities[correct] = F(1)
    else:
        probabilities[correct] = p
        probabilities[-1] = reject
        if noise == "worst_option":
            probabilities[adverse] = q
        else:
            probabilities.update({j:q/(n-1) for j in range(n) if j != correct})
    result = defaultdict(F)

    def extend(first, j, mass):
        if j == depth:
            result[first, j, "answer"] += mass
            return
        next_probs = ({first:F(1)} if j and noise in ("persistent", "worst_option") else probabilities)
        for a, prob in next_probs.items():
            if a == -1:
                result[-1, j+1, "refused"] += mass*prob
            elif j and first != a:
                result[-1, j+1, "conflict"] += mass*prob
            else:
                extend(a, j+1, mass*prob)
    extend(-1, 0, F(1))
    check(sum(result.values()) == 1)
    return tuple((key, count, why, p) for (key, count, why), p in result.items())
