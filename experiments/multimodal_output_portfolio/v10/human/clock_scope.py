"""揭示时点的敏感性。提示条件化、放回评分以及全候选固定分列。"""
import json
from pathlib import Path
import sys

import numpy as np

import generated as g
import information as h
import settlement as st


def fixed_scope(image, video, bootstrap):
    plans = {"image": ("image", [(0, s, 0, t, 0, 0) for s in range(5) for t in range(5)]),
             "video": ("video", [(0, s, 0, t, 0, 0) for s in range(5) for t in range(5)]),
             "hidden": ("image", [(1, 0, 1, 0, 0, 0)])}
    point, sample = {}, {}
    for name, plan in plans.items():
        w, p, group, _ = h.conditionals((image, video), plan, 0., (0, 0))
        z = 1. / h.values(w, p, group)[0]
        point[name] = dict(pooled=float(h.values(w.mean(0), p.mean(0), group)[0]),
                           separate=float(1. / z.mean()))
        sample[name] = dict(pooled=h.values(bootstrap @ w, bootstrap @ p, group)[0],
                            separate=1. / (bootstrap @ z))
    differences = {}
    for mode in ("pooled", "separate"):
        for a, b in (("image", "hidden"), ("video", "hidden"), ("image", "video")):
            trial = sample[a][mode] - sample[b][mode]
            differences[mode + "_" + a + "-" + b] = [point[a][mode] - point[b][mode]] + np.quantile(
                    trial, [.025, .975]).tolist()
    return dict(point=point, pairs=differences)


def slot_scope(x, y, permutations):
    """固定 p、h 列不重复，比较同提示的揭示增益与随机打乱最终分数的插件偏差。"""
    n = len(x)
    rows = np.zeros((len(permutations) + 1, 3))
    group_i = np.repeat(np.eye(5), 5, axis=0)
    group_v = np.tile(np.eye(5), (5, 1))
    individual = []
    for p, hidx in st.SLOTS:
        branch = np.eye(25)[5 * (x[:, p] - 1) + y[:, p] - 1]
        z = 1. / (h.H - g.loss(0.)[x[:, hidx] - 1, y[:, hidx] - 1])
        weighted = np.vstack([z, z[permutations]]) @ branch / n
        freq = np.broadcast_to(branch.mean(0), weighted.shape)
        first, flat = h.values(weighted, freq, group_i)
        later, _ = h.values(weighted, freq, group_v)
        assert np.ptp(flat) < 1.e-12
        vals = np.stack([first - flat, later - flat, first - later], axis=1)
        rows += vals / len(st.SLOTS)
        individual.append(vals[0].tolist())
    out = {}
    for col, key in enumerate(("image-hidden", "video-hidden", "image-video")):
        observed, null = rows[0, col], rows[1:, col]
        count = int((abs(null) >= abs(observed)).sum())
        out[key] = dict(observed=float(observed), permutation_mean=float(null.mean()),
                        permutation_interval=np.quantile(null, [.025, .975]).tolist(),
                        count=count, repetitions=len(null), abs_tail=(count + 1) / (len(null) + 1))
    return dict(results=out, individual=individual)


def collect(root):
    _, test, coverage = g.read(root)
    i = coverage["image"].index("DALLE_3")
    j = coverage["video"].index("Gen2")
    x, y = test[0][:, i], test[1][:, j]
    n = len(x)
    boot = np.random.default_rng(197233).multinomial(n, np.full(n, 1./n), size=9999) / n
    result = {}
    for key in ("different", "replacement"):
        left = st.reserve(x[:, None], key)
        right = st.reserve(y[:, None], key)
        result[key] = fixed_scope(left, right, boot)
    shuffled = np.random.default_rng(21679).permuted(np.broadcast_to(np.arange(n), (9999, n)), axis=1)
    result["slots"] = slot_scope(x, y, shuffled)
    return result


if __name__ == "__main__":
    print(json.dumps(collect(Path(sys.argv[1])), allow_nan=False))
