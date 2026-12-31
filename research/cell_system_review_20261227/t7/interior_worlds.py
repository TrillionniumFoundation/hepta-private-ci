"""Predeclared interior-peak families; never select worlds by fitted outcome."""
from fractions import Fraction
from itertools import product
import random


def catalog(protocol):
    c = protocol["family_catalog_order"]
    rows = list(product(c["absolute_center_numerators"], c["signs"],
                        c["q_denominators"], c["gamma_binary64"]))
    if len(rows) != len(protocol["replicate_seeds"]):
        raise ValueError("Catalog and predeclared seed counts differ")
    return {seed: {"center_numerator": magnitude * sign,
                   "center_denominator": protocol["center_denominator"],
                   "q_denominator": denominator, "gamma": gamma}
            for seed, (magnitude, sign, denominator, gamma)
            in zip(protocol["replicate_seeds"], rows)}


def worlds(spec, seed, count, protocol):
    rng = random.Random(seed)
    beta = Fraction.from_float(0.6)
    rho = Fraction(1, 2)
    q = Fraction(1, spec["q_denominator"])
    horizon = protocol["horizon"]
    v = sum(beta ** j for j in range(horizon)) * q
    a = -(beta ** horizon) * q
    center = Fraction(spec["center_numerator"], spec["center_denominator"])
    result = []
    for index in range(count):
        jitter_numerator = rng.choice(protocol["jitter_numerators"])
        jitter = Fraction(jitter_numerator, protocol["jitter_denominator"])
        m = center + jitter
        rewards = [float(a * (action - m)) for action in (-1, 1)]
        transition = [[float((1 - rho * action) / 2),
                       float((1 + rho * action) / 2)] for action in (-1, 1)]
        result.append({
            "reward": [rewards[:], rewards[:]],
            "transition": [[row[:] for row in transition] for _ in range(2)],
            "terminal": [float(v * state / rho - v * m) for state in (-1, 1)],
            "initial": [0.5, 0.5], "beta": float(beta), "gamma": spec["gamma"],
            "construction": {"world_index": index, "jitter_numerator": jitter_numerator,
                             "m_exact": str(m), "q_exact": str(q),
                             "coefficient_rounding": "exact Fraction then one binary64 round"},
        })
    return result
