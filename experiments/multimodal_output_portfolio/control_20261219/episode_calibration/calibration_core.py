"""Exact bounds and finite-policy calibration, separate from generator training."""
from fractions import Fraction as F
import math

import numpy as np


def ceil_div(numerator, denominator):
    return -(-numerator // denominator)


def exp_enclosure(x, bits=128, terms=48):
    """Outward integer Taylor enclosure; |x| <= 2, no libm gate decisions."""
    x = F(x)
    if abs(x) > 2 or terms < 4 or bits < 32:
        raise ValueError("Outside the registered exponential profile")
    scale, z = 1 << bits, abs(x)
    lo = hi = total_lo = total_hi = scale
    for k in range(1, terms + 1):
        lo = lo * z.numerator // (z.denominator * k)
        hi = ceil_div(hi * z.numerator, z.denominator * k)
        total_lo += lo
        total_hi += hi
    tail = ceil_div(hi * z.numerator * (terms + 2),
                    (terms + 1) * (z.denominator * (terms + 2) - z.numerator))
    total_hi += tail
    if x < 0:
        return scale * scale // total_hi, ceil_div(scale * scale, total_lo)
    return total_lo, total_hi


def hoeffding_radius(n, log_upper=10, decimal_grid=10**12):
    """Rational upper sqrt(log_upper/(2*n)); integer comparisons are exact."""
    if n <= 0 or log_upper <= 0 or decimal_grid <= 0:
        raise ValueError("Positive radius parameters required")
    target = log_upper * decimal_grid**2
    numerator = math.isqrt(target // (2 * n))
    if 2 * n * numerator**2 < target:
        numerator += 1
    return F(numerator, decimal_grid)


def cdf_counts(probabilities, bits):
    """Normalize exact float64 rationals, then take exact dyadic CDF floors."""
    p = np.asarray(probabilities, dtype=np.float64)
    if not np.all(np.isfinite(p)) or np.min(p) < 0:
        raise ValueError("Invalid probability table")
    mass = p.sum(axis=-1, keepdims=True)
    if np.max(np.abs(mass - 1)) > 1e-12:
        raise ValueError("Probability mass is not normalized")
    if type(bits) is not int or not 1 <= bits <= 60:
        raise ValueError("CDF denominator must fit signed integer sampling")
    denominator = 1 << bits
    cdf = np.empty(p.shape, dtype=np.int64)
    for row, output in zip(p.reshape(-1, p.shape[-1]), cdf.reshape(-1, p.shape[-1])):
        ratios = [float(value).as_integer_ratio() for value in row]
        common = max(d for _, d in ratios)
        integers = [numerator * (common // d) for numerator, d in ratios]
        total, cumulative = sum(integers), 0
        for i, weight in enumerate(integers):
            cumulative += weight
            output[i] = cumulative * denominator // total
    zero = np.zeros(cdf.shape[:-1] + (1,), dtype=np.int64)
    counts = np.diff(np.concatenate([zero, cdf], axis=-1), axis=-1)
    if np.min(counts) < 0 or not np.all(counts.sum(axis=-1) == denominator):
        raise ArithmeticError("CDF admission failed")
    if np.any(counts[p == 0] != 0):
        raise ArithmeticError("A structural zero gained sampling mass")
    return cdf, counts


def terminal_observables(graph, context, quality, emit, exp_bits, exp_terms):
    prices = [F.from_float(float(x)) for x in context[8:]]
    emission = F.from_float(float(emit))
    rewards, lows, highs, bad = [], [], [], []
    scale = 1 << exp_bits
    for counts, state in graph["nodes"]:
        reward = F(int(quality[state]), 100) - sum(n * p for n, p in zip(counts, prices)) - emission
        if not F(-2, 5) <= reward <= 1:
            raise ValueError("Reward outside fixed calibration bounds")
        lo, hi = exp_enclosure(-2 * reward, exp_bits, exp_terms)
        if not F(13, 100) <= F(lo, scale) <= F(hi, scale) <= F(223, 100):
            raise ArithmeticError("Exponential observation outside fixed bounds")
        rewards.append(reward)
        lows.append(lo)
        highs.append(hi)
        bad.append(int(quality[state] < 40))
    return rewards, lows, highs, bad


def population(graph, policy_counts, kernel_counts, observable, bits, horizon, exp_bits):
    """Integer forward mass; each terminal is padded to one common denominator."""
    denominator = 1 << bits
    mass = [0] * len(graph["nodes"])
    terminal = [0] * len(mass)
    mass[0] = 1
    for i, (counts, state) in enumerate(graph["nodes"]):
        depth = sum(counts)
        if depth == horizon and policy_counts[i, 0] != denominator:
            raise ValueError("Horizon policy must emit")
        terminal[i] = mass[i] * int(policy_counts[i, 0]) * denominator**(2 * (horizon - depth))
        if not mass[i]:
            continue
        for action in range(1, 5):
            action_mass = mass[i] * int(policy_counts[i, action])
            if not action_mass:
                continue
            next_counts = list(counts)
            next_counts[action - 1] += 1
            for successor in range(16):
                edge = int(kernel_counts[action - 1, state, successor])
                if edge:
                    dst = graph["lookup"][(tuple(next_counts), successor)]
                    if dst <= i:
                        raise ValueError("The frozen graph is not a DAG")
                    mass[dst] += action_mass * edge
    total = denominator**(2 * horizon + 1)
    if sum(terminal) != total:
        raise ArithmeticError("Exact terminal probability mass failed")
    return statistics(terminal, total, observable, exp_bits), terminal, total


def statistics(histogram, total, observable, exp_bits):
    rewards, lows, highs, bad = observable
    if sum(int(x) for x in histogram) != total:
        raise ArithmeticError("Incomplete terminal histogram")
    live = [(i, int(count)) for i, count in enumerate(histogram) if count]
    return {
        "F": F(sum(count * bad[i] for i, count in live), total),
        "L": sum((count * rewards[i] for i, count in live), F(0)) / total,
        "M_lo": F(sum(count * lows[i] for i, count in live), total * (1 << exp_bits)),
        "M_hi": F(sum(count * highs[i] for i, count in live), total * (1 << exp_bits)),
    }


def sample_episodes(graph, policy_cdf, kernel_cdf, n, seed, bits, horizon):
    """One independent fixed-size draw block per episode; terminal node per draw."""
    rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence(seed)))
    draws = rng.integers(0, 1 << bits, size=(n, horizon, 2), dtype=np.int64)
    states = np.array([state for _, state in graph["nodes"]], dtype=np.int64)
    successors = np.full((len(states), 4, 16), -1, dtype=np.int64)
    for i, (counts, _) in enumerate(graph["nodes"]):
        if sum(counts) == horizon:
            continue
        for action in range(4):
            next_counts = list(counts)
            next_counts[action] += 1
            for target in range(16):
                successors[i, action, target] = graph["lookup"].get((tuple(next_counts), target), -1)
    node = np.zeros(n, dtype=np.int64)
    active = np.ones(n, dtype=bool)
    for step in range(horizon):
        ids = np.flatnonzero(active)
        action = (draws[ids, step, 0, None] >= policy_cdf[node[ids]]).sum(axis=1)
        active[ids[action == 0]] = False
        ids, action = ids[action != 0], action[action != 0] - 1
        target = (draws[ids, step, 1, None] >= kernel_cdf[action, states[node[ids]]]).sum(axis=1)
        node[ids] = successors[node[ids], action, target]
        if np.any(node < 0):
            raise ValueError("A sampled successor has no defined policy state")
    if any(sum(graph["nodes"][i][0]) != horizon for i in node[active]):
        raise ArithmeticError("Active episode did not reach forced emission")
    return node, draws


def confidence_bounds(sample, radius):
    return {
        "F": min(F(1), sample["F"] + radius),
        "L": max(F(-2, 5), sample["L"] - F(7, 5) * radius),
        "M": min(F(223, 100), sample["M_hi"] + F(21, 10) * radius),
    }


def exact_pool(bounds, mode, failure_budget=F(1, 10)):
    """All vertices of the finite root lottery; exact rational feasibility."""
    n = len(bounds)
    vertices = []
    for i in range(n):
        if bounds[i]["F"] <= failure_budget:
            vertices.append(tuple(F(int(j == i)) for j in range(n)))
        for j in range(i):
            fi, fj = bounds[i]["F"], bounds[j]["F"]
            if fi == fj:
                continue
            wi = (fj - failure_budget) / (fj - fi)
            if 0 <= wi <= 1:
                w = [F(0)] * n
                w[i], w[j] = wi, 1 - wi
                vertices.append(tuple(w))
    if not vertices:
        return {"status": "infeasible", "vertices": 0}
    key = "L" if mode == "expected" else "M"
    sign = -1 if mode == "expected" else 1
    objective = lambda w: sign * sum(x * b[key] for x, b in zip(w, bounds))
    best = min(vertices, key=objective)
    values = {k: sum(x * b[k] for x, b in zip(best, bounds)) for k in ("F", "L", "M")}
    if sum(best) != 1 or min(best) < 0 or values["F"] > failure_budget:
        raise ArithmeticError("Exact mixture constraint failed")
    return {"status": "optimal", "vertices": len(vertices), "weights": best,
            "bounds": values, "minimization_objective": objective(best)}
