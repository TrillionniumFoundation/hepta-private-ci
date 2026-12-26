"""Private paired sufficient statistics, blinded policy fitting and subgroup summaries."""

import numpy as np
from blend_rule import SEEDS, sample_weights

import recursive_value as rv
from outcome import actual, utility
from policy_tree import MENU, PRICE, READS, Tree, recover
from train_nine import SCHEMES, key

MODES = (*READS, "now")
DRAWS = 32768
DRAW_SEED = 913527
TESTS = {
    "feedback": (("hepta", "E", "flex"), ("hepta", "E", "commit")),
    "training": (("hepta", "E", "flex"), ("hepta", "S", "flex")),
    "dynamics": (("hepta", "E", "flex"), ("direct", "E", "flex")),
}


def names():
    for seed in SEEDS:
        for kind, arms in SCHEMES.items():
            for arm in arms:
                yield kind, seed, arm


def fit(train, grades):
    tab = rv.estimate(train, utility(grades))
    plans = {}
    for m in MODES:
        if m == "now":
            plan = (Tree(0),) * rv.ROOTS
            v = rv.branch(tab, plan)[0]
        else:
            v, plan = rv.solve(tab, m)
        plans[m] = {"J": v, "nodes": [t.record() for t in plan]}
    if any(plans["flex"]["J"] + rv.ERROR + 1e-14 < r["J"] for r in plans.values()):
        raise ArithmeticError("suboptimal fit")
    return plans


def plan_for(record, m):
    return tuple(recover(r) for r in record[m]["nodes"])


def summary(law, u, grades, plan):
    stats, actions, bits = rv.trace(law, u, plan)
    q = actual(grades, actions)
    prob = sample_weights(law.actor)
    costs = np.array([MENU[j].cost for j in actions])
    net = q.sum(1) / 8 + q.min(1) / 2 - costs / 128
    np.testing.assert_allclose(
        -np.expm1(-4 * net) / 4, u[np.arange(len(actions)), actions], rtol=0, atol=1e-14
    )
    order = np.array([0 if not MENU[j].path else MENU[j].path[0] for j in actions])
    stats.update(
        {
            "quality": (prob @ q).tolist(),
            "weakest": float(prob @ q.min(1)),
            "mean_net": float(prob @ net),
            "first": np.bincount(order, minlength=3).tolist(),
            "messages": np.bincount(bits, minlength=3).tolist(),
        }
    )
    return stats


def split_summary(law, grades, plans):
    u = utility(grades)
    items = {}
    for mode in MODES:
        plan = plan_for(plans, mode)
        items[mode] = summary(law, u, grades, plan)
        if mode == "flex":
            for label, rows in (("hidden", law.b < 2), ("disclosed", law.b >= 2)):
                sub = rv.Law(law.actor[rows], law.b[rows], law.z[rows])
                items[mode][label] = summary(sub, u[rows], grades[rows], plan)
    return items


def by_actor(law, grades, plan):
    u = utility(grades)
    _, actions, bits = rv.trace(law, u, plan)
    value = u[np.arange(len(actions)), actions]
    ids, group, n = np.unique(law.actor, return_counts=True, return_inverse=True)
    cell = group * 16 + 4 * law.b + law.z
    parts = [
        np.bincount(cell, weights=v / n[group], minlength=len(ids) * 16).reshape(
            len(ids), 16
        )
        for v in (np.ones(len(bits)), value, bits)
    ]
    return tuple(parts)


def draws(n):
    if n < 2:
        raise ValueError("need at least two sampling units")
    rng = np.random.default_rng(DRAW_SEED)
    resample = rng.multinomial(n, [1 / n] * n, size=DRAWS) / n
    return np.vstack((np.ones((1, n)) / n, (1 - np.eye(n)) / (n - 1), resample))


def nonlinear(parts, w):
    p, s, bits = ((w @ x).reshape(len(w), 4, 4) for x in parts)
    inner = s - np.divide(s * s, p, out=np.zeros_like(p), where=p > 0) - PRICE * bits
    root = inner.sum(2)
    mass = p.sum(2)
    return (
        root - np.divide(root * root, mass, out=np.zeros_like(root), where=mass > 0)
    ).sum(1)


def comparisons(law, panels, rules, observed):
    n = len(np.unique(law.actor))
    w = draws(n)
    results = {}
    needed = {item for pair in TESTS.values() for item in pair}
    series = {}
    for kind, arm, mode in sorted(needed):
        estimates = []
        for seed in SEEDS:
            name = key(kind, seed, arm)
            plan = plan_for(rules[name]["plans"], mode)
            stats = by_actor(law, panels[name], plan)
            v = np.concatenate(
                [nonlinear(stats, part) for part in np.array_split(w, 8)]
            )
            if abs(observed[name][mode]["J"] - v[0]) > 1e-14:
                raise ArithmeticError("incorrect statistic")
            estimates.append(v)
        series[(kind, arm, mode)] = np.mean(estimates, axis=0)
    for label, (a, b) in TESTS.items():
        d = series[a] - series[b]
        paired = d[1 + n :]
        bound = float(np.quantile(paired, 0.05 / len(TESTS)))
        results[label] = {
            "contrast": [list(a), list(b)],
            "gain": float(d[0]),
            "paired_interval": np.quantile(paired, [0.025, 0.975]).tolist(),
            "one_sided_adjusted_lower": bound,
            "support": bound > 0,
            "leave_one_range": [float(d[1 : n + 1].min()), float(d[1 : n + 1].max())],
            "positive_draws": int((paired > 0).sum()),
        }
    return results


def means(observed):
    result = {}
    for kind, arms in SCHEMES.items():
        for arm in arms:
            result[f"{kind}-{arm}"] = {}
            for m in MODES:
                block = [observed[key(kind, s, arm)][m] for s in SEEDS]

                def avg(items):
                    return {
                        k: np.mean([r[k] for r in items], axis=0).tolist()
                        for k in (
                            "J",
                            "ce",
                            "mean_bits",
                            "mean_purchases",
                            "mean_credits",
                            "quality",
                            "weakest",
                            "mean_net",
                        )
                    }

                row = avg(block)
                if m == "flex":
                    row.update(
                        {p: avg([r[p] for r in block]) for p in ("hidden", "disclosed")}
                    )
                result[f"{kind}-{arm}"][m] = row
    return result
