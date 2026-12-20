"""Compile a calibrated root lottery to a feasible exact integer execution law."""
from fractions import Fraction as F

import numpy as np


def compile_lottery(weights, candidate_bounds, mode, bits=40, failure_budget=F(1, 10)):
    """Round toward the lower-failure endpoint, retaining the declared risk bound."""
    if mode not in ("expected", "entropic") or type(bits) is not int or not 1 <= bits <= 60:
        raise ValueError("Unsupported execution profile")
    weights, candidate_bounds = tuple(weights), tuple(candidate_bounds)
    quantities = [*weights, failure_budget, *(b[key] for b in candidate_bounds for key in ("F", "L", "M"))]
    if any(isinstance(x, bool) or not isinstance(x, (int, F)) for x in quantities):
        raise ValueError("Lottery weights and bounds must use exact integers or Fractions")
    weights = tuple(F(x) for x in weights)
    if len(weights) != len(candidate_bounds) or not weights or min(weights) < 0 or sum(weights) != 1:
        raise ValueError("Invalid lottery weights")
    support = [i for i, w in enumerate(weights) if w]
    if len(support) > 2:
        raise ValueError("The registered root optimizer must return at most two atoms")
    for bound in candidate_bounds:
        if not (0 <= bound["F"] <= 1 and F(-2, 5) <= bound["L"] <= 1 and F(13, 100) <= bound["M"] <= F(223, 100)):
            raise ValueError("Candidate bounds leave the registered calibration profile")
    before = {key: sum(w * b[key] for w, b in zip(weights, candidate_bounds)) for key in ("F", "L", "M")}
    if before["F"] > failure_budget:
        raise ValueError("Unqualified source lottery")
    denominator = 1 << bits
    counts = [0] * len(weights)
    if len(support) == 1:
        counts[support[0]] = denominator
    else:
        low, high = sorted(support, key=lambda i: (candidate_bounds[i]["F"], i))
        high_weight = weights[high]
        counts[high] = high_weight.numerator * denominator // high_weight.denominator
        counts[low] = denominator - counts[high]
    after = {key: sum(F(k, denominator) * b[key] for k, b in zip(counts, candidate_bounds)) for key in before}
    if sum(counts) != denominator or after["F"] > before["F"]:
        raise ArithmeticError("Integer compilation weakened the failure constraint")
    key, sign = ("L", -1) if mode == "expected" else ("M", 1)
    gap = sign * (after[key] - before[key])
    bound = (F(7, 5) if mode == "expected" else F(21, 10)) / denominator
    if not 0 <= gap <= bound:
        raise ArithmeticError("Source optimum or registered objective range is invalid")
    return {"counts": counts, "denominator": denominator, "before": before, "after": after,
            "minimization_objective_gap": gap, "gap_bound": bound}


def choose_once(counts, uniform):
    if any(type(x) is not int or x < 0 for x in counts):
        raise ValueError("Invalid integer lottery")
    if type(uniform) is not int or not 0 <= uniform < sum(counts):
        raise ValueError("Uniform integer outside the declared execution alphabet")
    cumulative = 0
    for index, count in enumerate(counts):
        cumulative += count
        if uniform < cumulative:
            return index
    raise ArithmeticError("Incomplete integer lottery")


def sample_lottery(graph, policy_cdfs, kernel_cdf, counts, n, seed, bits=40, horizon=4):
    """One immutable component ID per full episode, with independent step draws."""
    if type(bits) is not int or not 1 <= bits <= 60 or type(horizon) is not int or not 1 <= horizon <= 16:
        raise ValueError("Unsupported execution bounds")
    if type(n) is not int or n < 1 or any(type(k) is not int or k < 0 for k in counts):
        raise ValueError("Nonnegative integer root counts and a positive episode count are required")
    if sum(counts) != 1 << bits or len(counts) != len(policy_cdfs):
        raise ValueError("Lottery and policy catalogue do not match")
    policies, kernel_cdf = np.asarray(policy_cdfs), np.asarray(kernel_cdf)
    if policies.shape != (len(counts), len(graph["nodes"]), 5) or kernel_cdf.shape != (4, 16, 16):
        raise ValueError("Incomplete candidate or transition table")
    for cdf in (policies, kernel_cdf):
        if cdf.dtype.kind not in "iu" or np.any(cdf[..., 0] < 0) or np.any(cdf[..., -1] != 1 << bits):
            raise ValueError("CDF must be an exact complete integer table")
        if np.any(cdf[..., 1:] < cdf[..., :-1]):
            raise ValueError("Nonmonotone CDF")
    rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence(seed)))
    draws = rng.integers(0, 1 << bits, size=(n, 1 + 2 * horizon), dtype=np.int64)
    component = (draws[:, 0, None] >= np.cumsum(np.array(counts, dtype=np.int64))).sum(axis=1)
    component.setflags(write=False)
    policies = policies.astype(np.int64, copy=False)
    kernel_cdf = kernel_cdf.astype(np.int64, copy=False)
    states = np.array([state for _, state in graph["nodes"]], dtype=np.int64)
    successors = np.full((len(states), 4, 16), -1, dtype=np.int64)
    for i, (calls, _) in enumerate(graph["nodes"]):
        if sum(calls) == horizon:
            if np.any(policies[:, i, 0] != 1 << bits):
                raise ValueError("All components must emit at the horizon")
            continue
        for a in range(4):
            nxt = list(calls)
            nxt[a] += 1
            for target in range(16):
                successors[i, a, target] = graph["lookup"].get((tuple(nxt), target), -1)
    node = np.zeros(n, dtype=np.int64)
    active = np.ones(n, dtype=bool)
    for step in range(horizon):
        ids = np.flatnonzero(active)
        action = (draws[ids, 1 + 2 * step, None] >= policies[component[ids], node[ids]]).sum(axis=1)
        active[ids[action == 0]] = False
        ids, action = ids[action != 0], action[action != 0] - 1
        target = (draws[ids, 2 + 2 * step, None] >= kernel_cdf[action, states[node[ids]]]).sum(axis=1)
        node[ids] = successors[node[ids], action, target]
        if np.any(node < 0):
            raise ValueError("Sampled successor absent from the complete candidate")
    if any(sum(graph["nodes"][i][0]) != horizon for i in node[active]):
        raise ArithmeticError("An active episode did not reach forced emission")
    return node, component, draws
