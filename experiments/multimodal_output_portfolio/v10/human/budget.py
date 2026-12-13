"""在逐请求的生成对象数上限内，优化有价查询、候选替换和联合交付。"""
import json
from pathlib import Path
import sys

import numpy as np

import generated as g


FEES = (0., .005, .01, .02)


def effort(m, k):
    # 两个查询是不同模态。没有查询或留用时，该模态只生成一件。
    i, _, j, _, a, b = np.ogrid[:m+1, :5, :k+1, :5, :m, :k]
    query = (i < m).astype(int) + (j < k)
    extra = ((i < m) & (i != a)).astype(int) + ((j < k) & (j != b))
    return query, extra


def train(data):
    image, video = map(g.joint, data)
    return (g.estimate(image, video, g.loss(g.ETA)), g.estimate(image, video, g.loss(0.)),
            g.estimate(image, video, np.ones((5, 5))))


def priced(precomputed, cap, ask, produce, eta):
    if cap not in (2, 3, 4) or ask < 0 or produce < 0 or eta not in (0., g.ETA):
        raise ValueError("预算或价格超出实验范围")
    moment, neutral, mass = precomputed
    query, extra = effort(*mass.shape[-2:])
    c = ask * query + produce * extra
    z = moment * np.exp(eta * c) + mass * np.expm1(eta * c) / eta if eta else neutral + mass * c
    return np.where(extra <= cap - 2, z, np.inf)


def value(tab, tree):
    return sum(tab[r] for r in tree)


def order(tab):
    """固定先验查询的模态。生成最多一查、任意两查及序贯阈值三族最优树。"""
    m, k = tab.shape[-2:]
    def winner(plans):
        return min(plans, key=lambda tree: value(tab, tree))
    def leaf(i, s, j, t):
        a, b = divmod(tab[i, s, j, t].argmin(), k)
        return (i, s, j, t, a, b)
    no = [leaf(m, 0, k, 0)]
    single = [no]
    full = [no]
    rules = [no]
    # 另一模态第二次查询的所有模型、备选和阈值，末端需保留首件。
    jidx, fallback = map(np.asarray, zip(*g.threshold_menu(k)))
    t = np.arange(5)
    for i in range(m):
        stops = [leaf(i, s, k, 0) for s in range(5)]
        single.append(stops)
        dynamic = []
        for s in range(5):
            plans = [[stops[s]]] + [[leaf(i, s, j, t) for t in range(5)] for j in range(k)]
            dynamic.extend(winner(plans))
        full.append(dynamic)
        for u in range(6):
            # 低于首阈值共用一次直接交付动作。没有观察第二个信号。
            low_cost = tab[i, :u, k, 0].sum(0)
            a, b = divmod(low_cost.argmin(), k)
            low = [(i, s, k, 0, a, b) for s in range(u)]
            if u == 5:
                rules.append(low)
                continue
            # 高于或等于阈值保留首件，不再替换它。第二通道可选不查或阈值。
            direct = tab[i, u:, k, 0, i].sum(0)
            b = direct.argmin()
            follow = tab[i, u:, :k, :, i].sum(0)
            costs = follow[jidx[:, None], t, fallback].sum(1)
            ix = costs.argmin()
            if direct[b] <= costs[ix]:
                high = [(i, s, k, 0, i, b) for s in range(u, 5)]
            else:
                high = [(i, s, jidx[ix], t, i, fallback[ix, t]) for s in range(u, 5) for t in range(5)]
            rules.append(low + high)
    return dict(fixed=no, single=winner(single), dynamic=winner(full), rule=winner(rules))


def solve(tab, cap):
    first = order(tab)
    second = order(tab.transpose(2, 3, 0, 1, 5, 4))
    out = {}
    for k in first:
        options = [first[k], [(i, s, j, t, a, b) for j, t, i, s, b, a in second[k]]]
        if cap == 4 and k == "rule":
            options.append(g.threshold(tab))
        out[k] = min(options, key=lambda tree: value(tab, tree))
    if not np.isfinite(value(tab, out["dynamic"])) or value(tab, out["dynamic"]) > min(
            value(tab, tree) for tree in out.values()) + 1.e-12:
        raise ArithmeticError("没有得到最优可行树")
    return out


def fit(train_values, cap, ask, produce):
    tab = priced(train_values, cap, ask, produce, g.ETA)
    plans = solve(tab, cap)
    nt = priced(train_values, cap, ask, produce, 0.)
    plans["neutral"] = solve(nt, cap)["dynamic"]
    if value(tab, plans["neutral"]) + 1.e-12 < value(tab, plans["dynamic"]):
        raise ArithmeticError("训练目标的策略排序有误")
    return plans


def score(data, tree, cap, ask, produce, eta=g.ETA):
    image, video = data
    m, k = image.shape[3], video.shape[3]
    i, s, j, t, a, b = np.asarray(tree).T
    nq = (i < m).astype(int) + (j < k)
    extra = ((i < m) & (i != a)).astype(int) + ((j < k) & (j != b))
    if (extra + 2).max() > cap:
        raise ValueError("存在超预算分支")
    x = image[:, i, s, a]
    y = video[:, j, t, b]
    weight = x.sum(-1) * y.sum(-1)
    assert abs(weight.sum(1) - 1.).max() < 1.e-12
    c = nq * ask + extra * produce
    loss = ((x @ g.loss(eta)) * y).sum(-1)
    obs = loss * np.exp(eta * c) + weight * np.expm1(eta * c) / eta if eta else loss + weight * c
    info = dict(queries=float((weight @ nq).mean()), extra=float((weight @ extra).mean()),
                maximum=int(2 + extra.max()), need_second=float((weight @ (nq == 2)).mean()))
    return obs.sum(1), info


def folds(trainable):
    ids = np.random.default_rng(79211).permutation(len(trainable[0])) % 5
    return [(train(tuple(x[ids != f] for x in trainable)), tuple(g.joint(x[ids == f]) for x in trainable))
            for f in range(5)]


def examine(precomputed, test, parts, cap, ask, produce, detailed=False):
    validation = {}
    for subset, held in parts:
        for name, tree in fit(subset, cap, ask, produce).items():
            observed, _ = score(held, tree, cap, ask, produce)
            validation.setdefault(name, []).extend(observed)
    validation = {k: float(g.ce(np.mean(obs), g.ETA)) for k, obs in validation.items()}
    selected = min(validation, key=validation.get)
    plans = fit(precomputed, cap, ask, produce)
    scores, probs = {}, {}
    for name, tree in plans.items():
        scores[name], probs[name] = score(test, tree, cap, ask, produce)
    scores["selected"] = scores[selected]
    test_values = {k: float(g.ce(v.mean(), g.ETA)) for k, v in scores.items()}
    summary = dict(cap=cap, query_fee=ask, extra_fee=produce, choice=selected, test=test_values,
                   query={k: v["queries"] for k, v in probs.items()},
                   extra={k: v["extra"] for k, v in probs.items()},
                   maximum={k: v["maximum"] for k, v in probs.items()})
    if detailed:
        contrasts = [("rule", "fixed"), ("rule", "single"), ("rule", "dynamic"),
                     ("dynamic", "fixed"), ("dynamic", "neutral"), ("selected", "fixed"),
                     ("single", "fixed"), ("neutral", "fixed"), ("dynamic", "single"),
                     ("selected", "single"), ("selected", "dynamic"), ("selected", "rule")]
        comparison = g.paired(scores, np.arange(len(test[0])), g.ETA, contrasts, seed=75908)
        other = {k: float(score(test, v, cap, ask, produce, 0.)[0].mean()) for k, v in plans.items()}
        summary.update(validation=validation, pairs=comparison["pairs"], effort=probs, means=other,
                       trees={k: np.asarray(v).tolist() for k, v in plans.items()})
    return summary


def collect(root):
    learn, held, coverage = g.read(root)
    test = tuple(map(g.joint, held))
    precomputed = train(learn)
    parts = folds(learn)
    main = examine(precomputed, test, parts, 3, .005, .005, detailed=True)
    grid = [examine(precomputed, test, parts, cap, ask, produce)
            for cap in (2, 3, 4) for ask in FEES for produce in FEES]
    return dict(coverage=coverage, main=main, grid=grid)


if __name__ == "__main__":
    print(json.dumps(collect(Path(sys.argv[1])), allow_nan=False))
