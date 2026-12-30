"""Exact rational local interfaces derived from the fixed sixteen-atom law.

No model/native imports. A future caller must bind actual sources/owners and
qualify primitive errors. Returned intervals are not rounded machine seeds.
"""
from fractions import Fraction as F
import jg_interval as I

PAIRS = ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3))
LAW_TO_PROJECT = (0, 2, 1, 3)


def law16(u):
    I.need(type(u) in (tuple, list) and len(u) == 4
           and all(type(x) is F and F(1, 16) <= x <= F(15, 16) for x in u),
           'Four exact probabilities in frozen law order T,A,I,V')
    coeff = (F(-1, 2),) + (F(-1, 16),) * 5
    masses, du, dc = [], [[] for _ in range(4)], [[] for _ in range(6)]
    for ordinal in range(16):
        bits = tuple((ordinal >> (3 - j)) & 1 for j in range(4))
        z = tuple(F(b) - x for b, x in zip(bits, u))
        base = F(1)
        for b, x in zip(bits, u):
            base *= x if b else 1 - x
        factor = 1 + sum((c * z[a] * z[b] for (a, b), c in zip(PAIRS, coeff)), F(0))
        mass = I.bounded(base * factor)
        I.need(mass > 0, 'Positive exact atom, no clipping')
        masses.append(mass)
        for j in range(4):
            interaction = sum((c * z[b if a == j else a] for (a, b), c in zip(PAIRS, coeff)
                               if a == j or b == j), F(0))
            du[j].append(I.bounded(mass * z[j] / (u[j] * (1 - u[j])) - base * interaction))
        for j, (a, b) in enumerate(PAIRS):
            dc[j].append(I.bounded(base * z[a] * z[b]))
    I.need(sum(masses, F(0)) == 1 and all(sum(x, F(0)) == 0 for x in (*du, *dc)),
           'Whole law normalization and all tangent columns')
    return {'p': tuple(masses), 'du_law_order': tuple(tuple(x) for x in du),
            'dc_diagnostic_only': tuple(tuple(x) for x in dc), 'coefficients_trainable': False,
            'law_order': ('T', 'A', 'I', 'V'), 'law_to_project': LAW_TO_PROJECT}


def law_vjp(u, probability_seed):
    I.need(len(probability_seed) == 16, 'Complete sixteen probability seeds')
    law = law16(u)
    out = tuple(I.total(I.scale(seed, a) for seed, a in zip(probability_seed, column))
                for column in law['du_law_order'])
    project = [None] * 4
    for law_index, project_index in enumerate(LAW_TO_PROJECT):
        project[project_index] = out[law_index]
    return {'law_probability_bar': out, 'project_probability_bar': tuple(project),
            'coefficient_owner_mutated': False, 'actual_kernel_vjp_called': False}


def softmax_seed(probabilities, value_seed, temperature=None):
    temperature = F(1) if temperature is None else temperature
    I.need(len(probabilities) == len(value_seed) and 2 <= len(probabilities) <= 16
           and all(type(x) is F and x > 0 for x in probabilities)
           and sum(probabilities, F(0)) == 1 and type(temperature) is F and temperature > 0,
           'Exact positive normalized softmax output and fixed temperature')
    mean = I.total(I.scale(g, p) for p, g in zip(probabilities, value_seed))
    return tuple(I.scale(I.sub(g, mean), p / temperature) for p, g in zip(probabilities, value_seed))


def exposure_vjp(alpha, drives, held_seed):
    I.need(len(alpha) == len(drives) == 4 and all(type(x) is F and x >= 0 for x in alpha)
           and sum(alpha, F(0)) == 1 and 1 <= len(held_seed) <= 400,
           'One simultaneous four-modal exposure')
    width = len(held_seed)
    I.need(all(len(row) == width and all(type(x) is F for x in row) for row in drives),
           'Complete exact drive buffers, same dimensionality')
    held = tuple(sum((a * row[j] for a, row in zip(alpha, drives)), F(0)) for j in range(width))
    drive_bar = tuple(tuple(I.scale(g, a) for g in held_seed) for a in alpha)
    share_bar = tuple(I.total(I.scale(g, x) for g, x in zip(held_seed, row)) for row in drives)
    return {'held_real': held, 'drive_bar': drive_bar, 'share_bar': share_bar,
            'actual_RN64_left_fold_reproduced': False, 'physical_pullback_qualified': False}
