"""Post hoc minimax-regret extension after the declared stress result."""
import json
import numpy as np

from history import ETA, Plans, assess, deploy, loss, optimize, solve_rows
from study import channel, digit_panels


def minimax(p0, p1, plans, steps=25):
    """Two endpoint laws cover their whole convex hull in relative moment regret."""
    endpoints = [optimize(p, plans) for p in (p0, p1)]
    low = np.array([f["lower"].min() for f in endpoints])
    high = np.array([f["upper"].min() for f in endpoints])
    n = len(plans.trees)
    left, right = np.zeros(n), np.ones(n)
    lower, upper = np.zeros(n), np.full(n, np.inf)
    witness = np.zeros(n)
    rounded_upper = upper.copy()
    rounded = np.empty_like(endpoints[0]["actions"])

    def relative(actions):
        m = np.exp(ETA*loss(actions, plans.bills))
        return np.log(np.stack([(m*p).sum(axis=(1, 2)) for p in (p0, p1)], axis=1))/ETA

    for step in range(steps+2):
        if step < 2:
            weight = np.full(n, float(step))
        else:
            weight = (left+right)/2
        scale0 = weight*np.exp(-ETA*high[0])
        scale1 = (1-weight)*np.exp(-ETA*high[1])
        c = scale0+scale1
        p = (scale0[:, None, None]*p0+scale1[:, None, None]*p1)/c[:, None, None]
        result = solve_rows(p, plans)
        lower = np.maximum(lower, result["lower"] + np.log(c)/ETA)
        cost = relative(result["actions"])
        regret = np.max(cost-low, axis=1)
        improved = regret < upper
        witness[improved] = weight[improved]
        upper = np.minimum(upper, regret)
        trial = np.rint(result["actions"]*64)/64
        gap = np.max(relative(trial)-low, axis=1)
        better = gap < rounded_upper
        rounded[better] = trial[better]
        rounded_upper = np.minimum(rounded_upper, gap)
        if step >= 2:
            increase = cost[:, 0]-high[0] > cost[:, 1]-high[1]
            left = np.where(increase, weight, left)
            right = np.where(increase, right, weight)
    if np.any(lower > upper+1e-11) or np.any(lower > rounded_upper+1e-11):
        raise AssertionError("incorrect robust bound")
    i = int(rounded_upper.argmin())
    executed, payload = deploy(plans, i, rounded[i])
    # A common price yields a lower bound even for mixtures of complete plans.
    w = witness[upper.argmin()]
    a, b = w*np.exp(-ETA*high[0]), (1-w)*np.exp(-ETA*high[1])
    all_plans = optimize((a*p0+b*p1)/(a+b), plans)
    common_lower = max(0., np.log(a+b)/ETA + float(all_plans["lower"].min()))
    if common_lower > lower.min()+1e-10:
        raise AssertionError("inconsistent common price")
    return i, executed, dict(endpoint_optima=high.tolist(), bisections=steps,
                            witness=float(w), randomized_lower=float(common_lower),
                            continuous_lower=float(lower.min()), continuous_upper=float(upper.min()),
                            largest_tree_gap=float(np.max(upper-lower)),
                            deployed_upper=float(rounded_upper[i]), payload=payload)


def trial(counts):
    plans = Plans()
    train = counts["control"]
    i, x, info = minimax(channel(train), channel(train, .15), plans)
    result = {}
    for split in ("control", "holdout"):
        result[split] = {}
        for level in (0., .075, .15):
            law = channel(counts[split], level)
            fit = optimize(law, plans)
            stats = assess(law, plans, i, x)
            stats["gap_upper"] = float(stats["risk"]-fit["lower"].min())
            stats["gap_lower"] = float(stats["risk"]-fit["upper"].min())
            result[split][str(level)] = stats
    return dict(model=info, measures=result)


def randomized(p0, p1, plans, steps=30):
    """A common dual price and a mixture of two complete causal policies."""
    bounds = [optimize(p, plans) for p in (p0, p1)]
    low = np.array([f["lower"].min() for f in bounds])
    high = np.array([f["upper"].min() for f in bounds])
    left, right, lower = 0., 1., 0.
    active = {}
    for k in range(steps+2):
        w = float(k) if k < 2 else (left+right)/2
        a, b = w*np.exp(-ETA*high[0]), (1-w)*np.exp(-ETA*high[1])
        sol = optimize((a*p0+b*p1)/(a+b), plans)
        lower = max(lower, np.log(a+b)/ETA + float(sol["lower"].min()))
        j = int(sol["upper"].argmin())
        x = sol["actions"][j]
        m = np.exp(ETA*loss(x[None], plans.bills[[j]])[0])
        values = np.array([(m*p).sum() for p in (p0, p1)])
        slope = np.subtract(*(values*np.exp(-ETA*high)))
        active[slope > 0] = (slope, j, x, values)
        if k >= 2:
            if slope > 0:
                left = w
            else:
                right = w
    if len(active) == 1:
        active[not next(iter(active))] = next(iter(active.values()))
    pos, neg = active[True], active[False]
    mix = -neg[0]/(pos[0]-neg[0]) if pos[0] != neg[0] else 1.
    weights = [mix, 1-mix]
    moments = pos[3]*mix + neg[3]*(1-mix)
    upper = (np.log(moments)/ETA-low).max()
    parts = []
    for w, (_, j, x, _) in zip(weights, (pos, neg), strict=True):
        rounded, payload = deploy(plans, j, x)
        parts.append((float(w), j, rounded, payload))
    if upper < lower-1e-11:
        raise ArithmeticError("invalid mixture bounds")
    return parts, dict(lower=float(lower), upper=float(upper), price=[left, right],
                       policies=[dict(weight=w, idx=j, payload=row) for w, j, _, row in parts])


def randomized_trial(counts):
    plans = Plans()
    train = counts["control"]
    parts, info = randomized(channel(train), channel(train, .15), plans)
    result = {}
    for split in ("control", "holdout"):
        result[split] = {}
        for level in (0., .075, .15):
            law = channel(counts[split], level)
            fit = optimize(law, plans)
            stats = [assess(law, plans, j, x) for _, j, x, _ in parts]
            weights = np.array([w for w, *_ in parts])
            risk = np.log(weights @ np.exp(ETA*np.array([s["risk"] for s in stats])))/ETA
            result[split][str(level)] = dict(
                risk=float(risk), gap_upper=float(risk-fit["lower"].min()),
                correct=float(weights @ [s["correct"] for s in stats]),
                mean_price=float(weights @ [s["mean_price"] for s in stats]))
    return dict(model=info, measures=result)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--mixture", action="store_true")
    scenario = randomized_trial if parser.parse_args().mixture else trial
    print(json.dumps(scenario(digit_panels()[0]), allow_nan=False, indent=2))
