"""在控制器私有评分与用户可见历史不同的情况下优化调和递推。"""
from functools import lru_cache
import itertools
import json
from pathlib import Path
import sys

import numpy as np

import generated as g
import information as h


MODES = ("hidden", "continue", "identity", "first", "both")


def twice(w, p):
    return h.perspective(h.perspective(w, p), p)


@lru_cache(maxsize=None)
def patterns(count):
    return np.asarray(list(itertools.product(range(count), repeat=5)))


def decision(signals, weight, choices, mode):
    """signals[s,j] 为按信号 s 决定查询 j 后的末端倒数矩。第 0 列代表停止。"""
    idx = np.arange(5)
    if mode in ("hidden", "first", "both"):
        take = signals.argmin(1)
        v = signals[idx, take]
        if mode == "hidden":
            z = h.aggregate(h.aggregate(v.sum()))
        elif mode == "first":
            z = twice(v, weight).sum()
        else:
            # 两票公开时，输入 signals 已经是第一层透视递推的结果。
            z = h.perspective(v, weight).sum()
        return take, float(h.aggregate(z))
    if mode == "continue":
        # 用户只看到查询与否。若查，固定 s 后最小的候选直接胜出。
        future = 1 + signals[:, 1:].argmin(1)
        kind = patterns(2)
        take = kind * future
    elif mode == "identity":
        kind = take = patterns(choices)
    else:
        raise ValueError("未定义的可见信息")
    group = np.eye(int(kind.max()) + 1)[kind]
    x = np.einsum("ls,lsg->lg", signals[idx, take], group)
    p = np.einsum("s,lsg->lg", weight, group)
    z = h.aggregate(twice(x, p).sum(1))
    # 对浮点舍入内的平局，优先选预期查询较少的动作。
    ties = np.flatnonzero(z <= z.min() + 1.e-13)
    ix = ties[np.argmin((take[ties] != 0) @ weight)]
    return take[ix], float(z[ix])


def candidate(z, mass, i, mode, restricted):
    m, k = z.shape[-2:]
    assert i < m
    seconds = [k] + ([restricted[1]] if restricted else list(range(k)))
    menus = []
    weight = mass[i, :, k, 0, 0, 0]
    table = np.zeros((5, len(seconds)))
    for s in range(5):
        options = []
        for ix, j in enumerate(seconds):
            rows = []
            for t in (range(5) if j < k else range(1)):
                a, b = restricted if restricted else divmod(z[i, s, j, t].argmin(), k)
                rows.append((i, s, j, t, a, b))
            x = np.array([z[row] for row in rows])
            p = np.array([mass[row] for row in rows])
            assert np.isfinite(x).all() and abs(p.sum() - weight[s]) < 1.e-12
            table[s, ix] = h.perspective(x, p).sum() if mode == "both" else x.sum()
            options.append(rows)
        menus.append(options)
    pick, value = decision(table, weight, len(seconds), mode)
    tree = list(itertools.chain.from_iterable(menus[s][pick[s]] for s in range(5)))
    return value, float(1. + weight @ (pick != 0)), tree


def solve(z, mass, mode, restricted=None):
    m, k = z.shape[-2:]
    a, b = restricted if restricted else divmod(z[m, 0, k, 0].argmin(), k)
    idle = (m, 0, k, 0, a, b)
    best = [(float(h.aggregate(h.aggregate(h.aggregate(z[idle])))), 0., ("image", [idle]))]
    for i in ([a] if restricted else range(m)):
        val, effort, rows = candidate(z, mass, i, mode, restricted)
        best.append((val, effort, ("image", rows)))
    axes = (2, 3, 0, 1, 5, 4)
    for j in ([b] if restricted else range(k)):
        val, effort, rows = candidate(z.transpose(axes), mass.transpose(axes), j, mode,
                                      (b, a) if restricted else None)
        rows = [(i, s, j, t, a0, b0) for j, t, i, s, b0, a0 in rows]
        best.append((val, effort, ("video", rows)))
    min_score = min(v[0] for v in best)
    return min((v for v in best if v[0] <= min_score + 1.e-13), key=lambda v: v[1])


def evaluate(w, p, group, plan, sizes):
    first, rows = plan
    i, s, j, t, _, _ = np.array(rows).T
    labels, null = (j, sizes[1]) if first == "image" else (i, sizes[0])
    public = {"continue": np.eye(2)[(labels != null).astype(int)],
              "identity": np.eye(null + 1)[labels], "first": group}
    both, hidden = h.values(w, p, group)
    y = {"hidden": hidden}
    for key, assignment in public.items():
        y[key] = 1. / h.aggregate(twice(w @ assignment, p @ assignment).sum(-1))
    y["both"] = both
    if np.min(np.diff(np.asarray(list(y.values())), axis=0)) < -1.e-11:
        raise ArithmeticError("信息细化不应使给定树的用户效用下降")
    return y


def run(learn, test, cap, fee, pair, restricted, boot=None):
    z = h.moments(learn, cap, fee)
    p = g.estimate(*learn, np.ones((5, 5)))
    out = {}
    trial = {}
    for mode in MODES:
        val, effort, plan = solve(z, p, mode, pair if restricted else None)
        w, weight, group, metrics = h.conditionals(test, plan, fee, pair)
        assert metrics["max_generated"] <= cap
        if restricted:
            assert metrics["changed"] == 0.
        sizes = z.shape[-2:]
        ys = evaluate(w.mean(0), weight.mean(0), group, plan, sizes)
        entry = dict(training=1. / val, query_train=effort, query_test=metrics["queries"],
                     observed=float(ys[mode]), actual_hidden=float(ys["hidden"]))
        if boot is not None:
            entry.update(metrics=metrics, cross={k: float(v) for k, v in ys.items()},
                         plan=[plan[0], np.asarray(plan[1]).tolist()])
            trial[mode] = evaluate(boot @ w, boot @ weight, group, plan, sizes)
        out[mode] = entry
    if boot is not None:
        pairs = {}
        for key in ("hidden", "identity", "first", "both"):
            gap = out["continue"]["observed"] - out[key]["cross"]["continue"]
            diff = trial["continue"]["continue"] - trial[key]["continue"]
            pairs[key] = [gap] + np.quantile(diff, [.025, .975]).tolist()
        out["continue_pairs"] = pairs
    return out


def collect(root):
    train, test, coverage = g.read(root)
    learn, held = (tuple(map(g.joint, z)) for z in (train, test))
    pair = (coverage["image"].index("DALLE_3"), coverage["video"].index("Gen2"))
    n = len(test[0])
    boot = np.random.default_rng(151073).multinomial(n, np.full(n, 1./n), size=9999) / n
    return dict(priced=run(learn, held, 3, .005, pair, False, boot),
                free=run(learn, held, 4, 0., pair, False, boot),
                unchanged={str(fee): run(learn, held, 2, fee, pair, True)
                           for fee in (0., .005, .01, .02)})


if __name__ == "__main__":
    print(json.dumps(collect(Path(sys.argv[1])), allow_nan=False))
