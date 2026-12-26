"""Separate finite-history check at a given reservation price, including failed debits."""

import itertools
import math
from fractions import Fraction
from functools import lru_cache

from policy_tree import MENU


def price(market, arm, coordinates, mu):
    scale = math.lcm(*(t.denominator for t in coordinates))
    w = [
        mass * (scale - 2 * int(x * scale))
        for mass, x in zip(market.weights, coordinates, strict=True)
    ]
    fee = [v * scale * (market.den // 16384) for v in market.weights]
    denominator = market.mass * scale * market.den * 64
    h = int(arm == "joint")
    live = 8 - h
    full = tuple(range(4))
    certificate = []
    for mode in "ELZB":
        matrix = market.pay[mode]

        @lru_cache(None)
        def settle(path, rows, attempt, matrix=matrix):
            return max(
                sum(w[z] * matrix[attempt][z][j] for z in rows)
                for j, entry in enumerate(MENU)
                if entry.path == path and entry.cost + 2 * attempt <= 8
            )

        def reserve(path, mode=mode):
            return 17 * (1 + len(path)) + 48 * int(
                mode == "E" or (mode == "L" and 2 in path)
            )

        certificate.append(
            Fraction(64 * settle((), full, 0), denominator) - mu * reserve(())
        )
        # Enumerate first observations and the distinct second attempts per observed group.
        for g in (1, 2):
            other = 3 - g
            cells = (
                tuple(z for z in full if not z & g),
                tuple(z for z in full if z & g),
            )
            for partition in ((full,), cells):
                for decisions in itertools.product((-1, 0, 1), repeat=len(partition)):
                    payoff = 8 * h * settle((), full, g)
                    if len(partition) == 2:
                        payoff -= 8 * live * sum(fee)
                    cost = reserve((g,))
                    for rows, d in zip(partition, decisions, strict=True):
                        if d < 0:
                            payoff += 8 * live * settle((g,), rows, 0)
                            continue
                        cost = max(cost, reserve((g, other)))
                        payoff += h * live * settle((g,), rows, other)
                        groups = (rows,)
                        if d:
                            payoff -= live**2 * sum(fee[z] for z in rows)
                            groups = tuple(
                                tuple(z for z in rows if bool(z & other) == bit)
                                for bit in (False, True)
                            )
                        payoff += live**2 * sum(
                            settle((g, other), group, 0) for group in groups
                        )
                    certificate.append(Fraction(payoff, denominator) - mu * cost)
    if len(certificate) != 100:
        raise ArithmeticError("shape count")
    return max(certificate)
