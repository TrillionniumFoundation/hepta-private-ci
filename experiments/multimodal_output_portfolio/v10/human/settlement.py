"""检查反馈和结算是否重用相同评分，比较按需与全额预留价格。"""
import itertools
import json
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import brentq

import generated as g
import budget as b


SLOTS = list(itertools.permutations(range(3), 2))
PRICE = .005


def reserve(z, reuse):
    """对各个候选独立预先分配一个结算栏与先导栏。"""
    n, m, _ = z.shape
    probs = np.eye(5)[z - 1]
    freq = probs.mean(2)
    table = np.zeros((n, m + 1, 5, m, 5))
    table[:, :m] = freq[:, :, :, None, None] * freq[:, None, None, :, :]
    table[:, m, 0] = freq
    if reuse == "different":
        ordered = SLOTS
    elif reuse == "replacement":
        ordered = list(itertools.product(range(3), repeat=2))
    elif reuse == "same":
        ordered = [(i, i) for i in range(3)]
    else:
        raise ValueError("未定义的评分分配")
    together = sum(probs[:, :, a, :, None] * probs[:, :, b, None, :] for a, b in ordered) / len(ordered)
    for i in range(m):
        table[:, i, :, i] = together[:, i]
    return table


def policies(learn, coverage):
    trees = b.fit(b.train(learn), 3, PRICE, PRICE)
    i = coverage["image"].index("DALLE_3")
    j = coverage["video"].index("Gen2")
    backup = coverage["video"].index("Pika_v1")
    m, k = (len(coverage[a]) for a in ("image", "video"))
    if trees["fixed"] != [(m, 0, k, 0, i, j)]:
        raise AssertionError("直接交付与既定基线不一致")
    trees["plain"] = [(m, 0, j, t, i, backup if t < 2 else j) for t in range(5)]
    trees["twins"] = g.fit(learn)[0]["threshold"]
    return trees


def load_tree(tree, m, k):
    i, s, j, t, a, v = np.asarray(tree).T
    asks = (i < m).astype(int) + (j < k)
    extra = ((i < m) & (i != a)).astype(int) + ((j < k) & (j != v))
    return (i, s, j, t, a, v), np.stack([asks, extra], axis=1)


def mix_by_charge(weight, loss_mass, units):
    # 先按查询与额外生成的合计单位数分桶，价格变化时只需一次小矩阵乘法。
    assert abs(weight.sum(1) - 1.).max() < 1.e-12
    unnormalized = weight + g.ETA * loss_mass
    output = unnormalized @ np.eye(5)[units.sum(1)]
    return output


def independent(data, tree):
    x, y = data
    (i, s, j, t, a, v), units = load_tree(tree, x.shape[3], y.shape[3])
    xx, yy = x[:, i, s, a], y[:, j, t, v]
    weight = xx.sum(-1) * yy.sum(-1)
    loss_mass = ((xx @ g.loss()) * yy).sum(-1)
    return mix_by_charge(weight, loss_mass, units)


def common(test, tree, p, h, mismatch=False):
    """先导只读 p 列。所有最终备选只读 h 列，在决策前统一指定。"""
    x, y = test
    n, m, k = len(x), x.shape[1], y.shape[1]
    if p == h or n < 2:
        raise ValueError("需要两列及两条以上提示")
    (i, s, j, t, a, v), units = load_tree(tree, m, k)
    first = np.column_stack((x[:, :, p] - 1, np.zeros(n, int)))
    second = np.column_stack((y[:, :, p] - 1, np.zeros(n, int)))
    active = (first[:, i] == s) & (second[:, j] == t)
    loss = g.loss()[x[:, a, h] - 1, y[:, v, h] - 1]
    if mismatch:
        # 固定先导行，对所有其他结算行取平均，保持候选身份、交付组合与结算列。
        loss = (loss.sum(0, keepdims=True) - loss) / (n - 1)
    return mix_by_charge(active.astype(float), loss * active, units)


def charge(table, mode, reservation, fee=PRICE):
    count = {"free": np.zeros(5), "ontime": np.arange(5), "reserved": np.full(5, reservation)}[mode]
    return (table @ np.exp(g.ETA * fee * count) - 1.) / g.ETA


def parity(summary, fixed, reservation):
    weights = summary.mean(0)
    if reservation == 0 or weights.sum() >= fixed:
        return dict(ontime=None, reserved=None)
    def excess(x):
        return weights @ np.exp(x * g.ETA * np.arange(5)) - fixed
    return dict(ontime=float(brentq(excess, 0., 2.)),
                reserved=float(np.log(fixed / weights.sum()) / (g.ETA * reservation)))


def report(tables, reservations, bootstrap):
    out = {}
    f = tables["fixed"].sum(1).mean()
    for mode in ("free", "ontime", "reserved"):
        vals = {k: charge(table, mode, reservations[k]) for k, table in tables.items()}
        if bootstrap and mode != "free":
            comparisons = [(k, "fixed") for k in tables if k != "fixed"]
            comparisons += [(k, "plain") for k in ("single", "rule", "dynamic", "twins")]
            out[mode] = g.paired(vals, np.arange(len(vals["fixed"])), g.ETA, comparisons, seed=900821)
        else:
            points = {k: float(g.ce(value.mean(), g.ETA)) for k, value in vals.items()}
            out[mode] = dict(score=points)
    out["break_even"] = {k: parity(data, f, reservations[k]) for k, data in tables.items()}
    return out


def collect(root):
    learn, test, coverage = g.read(root)
    trees = policies(learn, coverage)
    reservations = {k: int(load_tree(v, 6, 4)[1].max(0).sum()) for k, v in trees.items()}
    result = dict(coverage=coverage, reservations=reservations)
    for key in ("different", "replacement", "same"):
        law = tuple(reserve(d, key) for d in test)
        if key == "different":
            result["ex_ante_error"] = float(max(abs(l - g.joint(z)).max() for l, z in zip(law, test)))
        result[key] = report({k: independent(law, tree) for k, tree in trees.items()},
                             reservations, key == "different")
    for key in ("common", "mismatch"):
        slots = {tag: np.stack([common(test, tree, p, h, key == "mismatch") for p, h in SLOTS])
                 for tag, tree in trees.items()}
        result[key] = report({k: v.mean(0) for k, v in slots.items()}, reservations, key == "common")
        result[key]["slots"] = [{k: float(g.ce(charge(v[i], "ontime", reservations[k]).mean(), g.ETA))
                                 for k, v in slots.items()} for i in range(6)]
    return result


if __name__ == "__main__":
    print(json.dumps(collect(Path(sys.argv[1])), allow_nan=False))
