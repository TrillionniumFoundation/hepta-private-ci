"""后续复核，变动末端两次评分的联合律并检查有序量表上的占优关系。"""
import itertools
import json
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import linear_sum_assignment

import generated as g


def support():
    # 最终票数为 2 或 3，展开到 6 份等质量原子。点质量不需要重复存储。
    atom = sorted({tuple(np.repeat(values, 6 // k))
                   for k in (2, 3) for values in itertools.combinations_with_replacement(range(5), k)})
    vectors = np.array([np.bincount(row, minlength=5) for row in atom])
    index = np.full(7 ** 5, -1, int)
    index[vectors @ (7 ** np.arange(5))] = np.arange(len(vectors))
    return np.array(atom), index


def transport(cost):
    atom, _ = support()
    n = len(atom)
    bounds = np.empty((2, n, n))
    for i in range(n):
        for j in range(n):
            z = cost[atom[i, :, None], atom[j]]
            bounds[0, i, j] = z[linear_sum_assignment(z)].mean()
            bounds[1, i, j] = z[linear_sum_assignment(-z)].mean()
    return bounds


def encode(joint):
    _, index = support()
    mass = joint.sum(-1)[..., 0]
    denom = np.where(mass > 0, mass, 1.)[..., None, None]
    counts = 6 * joint / denom
    assert np.max(abs(counts - counts.round())) < 1.e-10
    code = index[counts.round().astype(int) @ (7 ** np.arange(5))]
    assert np.all((code >= 0) | (mass[..., None] == 0))
    return mass, np.maximum(0, code)


def robust_table(left, right, upper, prior=g.PRIOR):
    """给定已经发生的先导记录，允许最终两条评分使用任意耦合。"""
    p, x = left
    q, y = right
    m, k, n = x.shape[-1], y.shape[-1], len(p)
    arr = np.empty((m + 1, 5, k + 1, 5, m, k))
    for i, j in itertools.product(range(m + 1), range(k + 1)):
        costs = upper[x[:, i, :, None, :, None], y[:, j, None, :, None, :]]
        arr[i, :, j] = np.einsum("ns,nt,nstab->stab", p[:, i], q[:, j], costs) / n
    def prior_mass(size):
        z = np.full((size + 1, 5), .2)
        z[size] = [1., 0., 0., 0., 0.]
        return z
    pseudo = prior_mass(m)[:, :, None, None] * prior_mass(k)[None, None]
    return (n * arr + prior * pseudo[..., None, None] * arr[m, 0, k, 0]) / (n + prior)


def extremes(left, right, tree, bounds):
    p, x = left
    q, y = right
    i, s, j, t, a, b = np.asarray(tree).T
    weight = p[:, i, s] * q[:, j, t]
    vals = bounds[:, x[:, i, s, a], y[:, j, t, b]]
    return (vals * weight[None]).sum(-1)


def lower_sets():
    # 对任意两维都不随评分上升的损失，枚举其所有可能的超水平集。
    widths = list(itertools.combinations_with_replacement(range(6), 5))
    return np.arange(5)[None, None, :] < np.asarray(widths)[:, ::-1, None]


def count_joint(image, video, tree):
    # 一次查询与一次交付的联合概率，其分母整除 18。整数积分避免把舍入误差读成占优。
    i, s, j, t, a, b = np.asarray(tree).T
    x, y = 18 * image[:, i, s, a], 18 * video[:, j, t, b]
    assert np.max(abs(x - x.round())) < 1.e-12 and np.max(abs(y - y.round())) < 1.e-12
    out = np.einsum("nlu,nlv->nuv", x.round().astype(np.int64), y.round().astype(np.int64))
    assert np.all(out.sum((1, 2)) == 324)
    return out


def ordinal_gap(a, b):
    if not np.all(a.sum((1, 2)) == 324) or not np.all(b.sum((1, 2)) == 324):
        raise ValueError("末端联合整数频数有误")
    down = lower_sets()
    diff = np.sum((a - b).sum(0) * down, axis=(1, 2))
    unit = len(a) * 324
    return dict(max_excess=float(diff.max() / unit), max_gain=float(-diff.min() / unit),
                worse=int((diff > 0).sum()), better=int((diff < 0).sum()),
                nontrivial_max_numerator=int(diff[1:-1].max()), denominator=unit,
                worst_widths=down[1:-1][diff[1:-1].argmax()].sum(-1).tolist())


def worst_event_couplings():
    # 行对应按评分升序排列的六个图像原子，每行的可满足视频原子集合呈嵌套关系。
    atom, _ = support()
    widths = lower_sets().sum(-1)
    lo = np.zeros((len(widths), len(atom), len(atom)), int)
    hi = np.full_like(lo, 6)
    for r in range(6):
        d = (atom[None, None] < widths[:, atom[:, r], None, None]).sum(-1)
        hi = np.minimum(hi, r + d)
        lo = np.maximum(lo, r + 1 + d - 6)
    return np.stack([lo, hi]) / 6.


def sensitivity(image, video, left, right, candidates, laws):
    down = lower_sets()[1:-1]
    delta = (laws["threshold"] - laws["fixed"]).reshape(len(image), 25) / 324
    scores = delta @ down.reshape(len(down), 25).T
    rng = np.random.default_rng(75313)
    boot = rng.multinomial(len(image), np.ones(len(image)) / len(image), size=9999)
    centered = boot @ scores / len(image) - scores.mean(0)
    radius = np.quantile(abs(centered).max(1), .95)
    event = worst_event_couplings()
    def average(tree, table):
        p, x = left
        q, y = right
        i, s, j, t, a, b = np.asarray(tree).T
        weights = p[:, i, s] * q[:, j, t]
        yy = y[:, j, t, b]
        xx = x[:, i, s, a]
        freq = np.zeros(table.shape[-2:])
        np.add.at(freq, (xx, yy), weights / len(image))
        return (table[1:-1] * freq).sum((1, 2))
    worst = average(candidates["threshold"], event[1]) - average(candidates["fixed"], event[0])
    return dict(simultaneous_bootstrap_radius=float(radius),
                upper_for_nontrivial_max=float(radius + scores.mean(0).max()),
                worst_coupled_excess=float(worst.max()), worse_under_adversary=int((worst > 1.e-12).sum()),
                adverse_widths=down[worst.argmax()].sum(-1).tolist())


def choose(train, test):
    """仅在原训练组做五折选模。候选包括较强收缩，按验证指数矩最小选择。"""
    ids = np.random.default_rng(79211).permutation(len(train[0])) % 5
    all_scores = {}
    for f in range(5):
        fit = tuple(x[ids != f] for x in train)
        dev = tuple(g.joint(x[ids == f]) for x in train)
        for prior in (0., 20., 80., 320.):
            plans, _ = g.fit(fit, prior)
            for name, tree in plans.items():
                obs = g.outcomes(*dev, tree, g.loss())[0]
                all_scores.setdefault((name, prior), []).extend(obs)
    scores = {k: float(g.ce(np.mean(v), g.ETA)) for k, v in all_scores.items()}
    name, prior = min(scores, key=scores.get)
    plan = g.fit(train, prior)[0][name]
    obs = g.outcomes(*map(g.joint, test), plan, g.loss())[0]
    return plan, dict(selected=name, prior=prior, test=float(g.ce(obs.mean(), g.ETA)),
                      estimated={f"{k[0]}_{k[1]}": v for k, v in scores.items()})


def collect(root):
    train, test, coverage = g.read(root)
    plans, _ = g.fit(train)
    plans["cv"], validation = choose(train, test)
    bounds = transport(g.loss())
    robust = robust_table(*[encode(g.joint(z)) for z in train], bounds[1])
    minimax = g.solve(robust)
    plans.update({f"minimax_{k}": v for k, v in minimax.items() if k in ("adaptive", "threshold", "fixed")})
    image, video = map(g.joint, test)
    left, right = map(encode, (image, video))
    laws = {name: count_joint(image, video, tree) for name, tree in plans.items()}
    risk, ordinal, costs = {}, {}, {}
    for name, tree in plans.items():
        lo, hi = extremes(left, right, tree, bounds)
        independent = g.outcomes(image, video, tree, g.loss())[0]
        assert np.min(independent - lo) > -1.e-12 and np.min(hi - independent) > -1.e-12
        risk[name] = g.ce(np.array([lo.mean(), independent.mean(), hi.mean()]), g.ETA).tolist()
        ordinal[name] = ordinal_gap(laws[name], laws["fixed"])
        costs[name + "_upper"] = hi
        costs[name + "_lower"] = lo
    comparisons = [(k + "_upper", "fixed_lower") for k in ("adaptive", "threshold", "single", "cv")]
    comparisons += [("minimax_adaptive_upper", "minimax_fixed_upper"),
                    ("minimax_threshold_upper", "minimax_fixed_upper")]
    gaps = g.paired(costs, np.arange(len(image)), g.ETA, comparisons, seed=732623)
    return dict(coverage=coverage, risk=risk, ordinal_vs_fixed=ordinal,
                contrasts=gaps["pairs"], selection=validation,
                sensitivity=sensitivity(image, video, left, right, plans, laws),
                trees={k: np.asarray(v).tolist() for k, v in plans.items() if k.startswith("minimax") or k == "cv"})


if __name__ == "__main__":
    print(json.dumps(collect(Path(sys.argv[1])), allow_nan=False))
