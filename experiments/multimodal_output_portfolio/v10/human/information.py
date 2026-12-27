"""以历史中可见的先导信号为信息集，检验调和 NDU 的揭示时点。"""
import json
from pathlib import Path
import sys

import numpy as np

import generated as g
import budget as b

D = .58
H = 1.8


def aggregate(x):
    return x / (D + (1. - D) * x)


def perspective(w, p):
    """p f(w/p)，忽略零质量历史。"""
    denom = D * p + (1. - D) * w
    return np.divide(w * p, denom, out=np.zeros_like(denom, dtype=float), where=denom > 0.)


def moments(data, cap, fee):
    query, extra = b.effort(data[0].shape[3], data[1].shape[3])
    result = 0.
    for effort in range(5):
        cost = 1. / (H - g.loss(0.) - fee * effort)
        if cost.min() <= 0.:
            raise ValueError("调和终值必须严格为正")
        result = result + g.estimate(*data, cost) * ((query + extra) == effort)
    return np.where(extra <= cap - 2, result, np.inf)


def best_order(z, mass, recursive):
    """先查第一模态。取所有分支值时保留与空查询相同的时钟。"""
    m, k = z.shape[-2:]
    def immediate(i, s, j, t):
        a, b0 = divmod(z[i, s, j, t].argmin(), k)
        return (i, s, j, t, a, b0)
    def eval_branch(leaves):
        x = np.array([z[r] for r in leaves])
        p = np.array([mass[r] for r in leaves])
        assert np.isfinite(x).all()
        return (float(perspective(perspective(x, p).sum(), p.sum())) if recursive else float(x.sum()),
                leaves)
    roots = [eval_branch([immediate(m, 0, k, 0)])]
    for i in range(m):
        price, tree = 0., []
        for s in range(5):
            options = [eval_branch([immediate(i, s, k, 0)])]
            options += [eval_branch([immediate(i, s, j, t) for t in range(5)]) for j in range(k)]
            branch_price, rows = min(options, key=lambda x: x[0])
            price += branch_price
            tree.extend(rows)
        roots.append((price, tree))
    return min(roots, key=lambda x: x[0])


def solve(z, p, recursive):
    i_score, i_tree = best_order(z, p, recursive)
    v_score, v_tree = best_order(z.transpose(2, 3, 0, 1, 5, 4),
                                 p.transpose(2, 3, 0, 1, 5, 4), recursive)
    if i_score <= v_score:
        return ("image", i_tree), i_score
    return ("video", [(i, s, j, t, a, c) for j, t, i, s, c, a in v_tree]), v_score


def plans(learn, cap, fee):
    data = tuple(map(g.joint, learn))
    triple = b.train(learn)
    mass = triple[2]
    z = moments(data, cap, fee)
    a, v = divmod(z[-1, 0, -1, 0].argmin(), z.shape[-1])
    out = {"fixed": ("image", [(z.shape[-2], 0, z.shape[-1], 0, a, v)])}
    out["nested"] = solve(z, mass, True)[0]
    out["flat"] = solve(z, mass, False)[0]
    out["neutral"] = solve(b.priced(triple, cap, fee, fee, 0.), mass, False)[0]
    out["exp"] = solve(b.priced(triple, cap, fee, fee, g.ETA), mass, False)[0]
    return out


def conditionals(data, plan, fee, reference):
    first, rows = plan
    i, s, j, t, a, v = np.asarray(rows).T
    image, video = data
    m, k = image.shape[3], video.shape[3]
    x, y = image[:, i, s, a], video[:, j, t, v]
    weight = x.sum(-1) * y.sum(-1)
    assert np.max(abs(weight.sum(-1) - 1.)) < 1.e-12
    query = (i < m).astype(int) + (j < k)
    extra = ((i < m) & (i != a)).astype(int) + ((j < k) & (j != v))
    cost = fee * (query + extra)
    l = g.loss(0.)
    w = np.einsum("nlu,nlv,luv->nl", x, y, 1. / (H - l[None] - cost[:, None, None]))
    mean_loss = float(np.mean(np.sum((x @ l) * y, axis=(1, 2))))
    changed = (a != reference[0]) | (v != reference[1])
    stats = dict(score_loss=mean_loss, charges=float((weight @ cost).mean()),
                 changed=float((weight @ changed).mean()), queries=float((weight @ query).mean()),
                 max_generated=int(2 + extra.max()))
    return w, weight, np.eye(5)[s if first == "image" else t], stats


def values(w, p, group):
    next_w = perspective(w, p) @ group
    next_p = p @ group
    z = aggregate(perspective(next_w, next_p).sum(-1))
    flat = aggregate(aggregate(aggregate(w.sum(-1))))
    return 1. / z, 1. / flat


def evaluate(test, policies, cap, fee, reference, bootstrap, differences):
    point = {}
    trial = {}
    for name, plan in policies.items():
        w, p, group, item = conditionals(test, plan, fee, reference)
        assert item["max_generated"] <= cap
        y, flat = values(w.mean(0), p.mean(0), group)
        assert y >= flat - 1.e-12
        point[name] = dict(nested=float(y), flat=float(flat), timing=float(y - flat), **item)
        trial[name] = values(bootstrap @ w, bootstrap @ p, group)
    gaps = {}
    for a, h in differences:
        for i, method in enumerate(("nested", "flat")):
            delta = trial[a][i] - trial[h][i]
            gap = point[a][method] - point[h][method]
            gaps[method + "_" + a + "-" + h] = [float(gap)] + np.quantile(delta, [.025, .975]).tolist()
    return dict(point=point, pairs=gaps, trees={k: [v[0], np.array(v[1]).tolist()] for k, v in policies.items()})


def collect(root):
    learn, test, coverage = g.read(root)
    test = tuple(map(g.joint, test))
    n = len(test[0])
    bootstrap = np.random.default_rng(197233).multinomial(n, np.full(n, 1./n), size=9999) / n
    i, j = coverage["image"].index("DALLE_3"), coverage["video"].index("Gen2")
    same = [(i, s, j, t, i, j) for s in range(5) for t in range(5)]
    audit = {"hidden": ("image", [(6, 0, 4, 0, i, j)]), "image": ("image", same), "video": ("video", same)}
    timing = evaluate(test, audit, 2, 0., (i, j), bootstrap,
                      [("image", "hidden"), ("video", "hidden"), ("image", "video")])
    result = dict(coverage=coverage, audit=timing)
    for key, cap, fee in (("priced", 3, .005), ("free", 4, 0.)):
        policies = plans(learn, cap, fee)
        baseline = policies["fixed"][1][0][-2:]
        result[key] = evaluate(test, policies, cap, fee, baseline, bootstrap,
                               [("nested", tag) for tag in ("fixed", "flat", "neutral", "exp")])
    return result


if __name__ == "__main__":
    print(json.dumps(collect(Path(sys.argv[1])), allow_nan=False))
