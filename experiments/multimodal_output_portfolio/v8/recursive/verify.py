"""独立遍历小树的 4,096 个末端联合动作并以有理数检验翻转。"""
from fractions import Fraction as Q
from itertools import combinations, product
from math import prod
from pathlib import Path
import json
import numpy as np
from nested import Rule, law, rc, tx, solve, root


def legal_actions(cap):
    mask = np.array(list(product(range(8), repeat=4)))
    return mask[rc.TILES[mask].sum(-1) <= cap]


def enumerate_small(tab, h, cap, rule):
    # 直接枚举。缓存只按条件 T,b_T 存储原始末端最小和与 c 概率。
    e, m, l, p, q = tab
    n = len(e)
    legal = legal_actions(cap)
    leaf = {}
    for t in combinations(range(n), 4):
        for z in product((0, 1), repeat=4):
            atom = []
            for c in product((0, 1), repeat=4):
                cp = prod(q[i, j] if k else 1. - q[i, j] for i, j, k in zip(t, z, c))
                price = sum(l[i, j, k, legal[:, a]] for a, (i, j, k) in enumerate(zip(t, z, c)))
                atom.append((cp, price.min()))
            leaf[t, z] = atom
    adaptive, fixed = [], []
    for s in combinations(range(n), h):
        early = sum(e[i] for i in range(n) if i not in s)
        ts = list(combinations(s, 4))
        ex = np.zeros(len(ts))
        val = 0.
        for b in product((0, 1), repeat=h):
            obs = dict(zip(s, b))
            bp = prod(p[i] if j else 1. - p[i] for i, j in obs.items())
            av = []
            for t in ts:
                mid = early + sum(m[i, j] for i, j in obs.items() if i not in t)
                atoms = leaf[t, tuple(obs[i] for i in t)]
                av.append(rule.f(sum(pc * rule.f((mid + last) / n) for pc, last in atoms)))
            val += bp * min(av)
            ex += bp * np.array(av)
        adaptive.append(rule.f(val))
        fixed.append(rule.f(ex.min()))
    return np.array(adaptive), np.array(fixed)


def independent():
    rng = np.random.default_rng(2640)
    worst = worst_clip = 0.
    for cap, kind in product((4, 772, 1220), ("power", "harmonic")):
        n, h = 6, 5
        e, m, l = [rng.uniform(.15, 3., shape) for shape in ((n,), (n, 2), (n, 2, 2, 8))]
        p, q = rng.uniform(size=n), rng.uniform(size=(n, 2))
        p[:2], q[:2, 1] = [0., 1.], [1., 0.]
        # 使部分不兼容的基准加改变量越过零。
        m[0, 1] = 23.
        tab = e, m, l, p, q
        rule = Rule(kind)
        sol = solve(tab, h, rule, cap, details=True, fixed=True)
        adaptive, fixed = enumerate_small(tab, h, cap, rule)
        low, high = sol["brackets"]
        assert (low <= adaptive + 1.e-11).all() and (adaptive <= high + 1.e-11).all()
        worst_clip = max(worst_clip, float((low - adaptive).max()), float((adaptive - high).max()))
        for j, s in enumerate(rc.combos(n, h)):
            exact = root(tab, s, sol["dw"], rule)
            pre = root(tab, s, sol["dw"], rule, "fixed")
            worst = max(worst, abs(exact["value"] - adaptive[j]), abs(pre["value"] - fixed[j]))
        worst = max(worst, abs(sol["value"] - adaptive.min()),
                    abs(sol["pre"]["value"] - fixed.min()))
    assert worst < 1.e-11
    return dict(cases=6, max_error=float(worst), max_bound_violation=worst_clip)


def regress():
    w = np.random.default_rng(2013).normal(0., .5, 48)
    data = tx.population(8, 2019)
    diff = 0.
    old = tx.law(w, *data)
    fixed = law(w, *data, Rule("power"), dynamic=False)
    diff = max(diff, max(abs(a - b).max() for a, b in zip(old, fixed)))
    for rule in (Rule("power", 1.), Rule("harmonic", 1.)):
        tab = law(w, *data, rule)
        flat = rc.solve(*tab, h=5)
        new = solve(tab, 5, rule, fixed=True)
        diff = max(diff, abs(flat["value"] / 8 - new["value"]),
                   abs(flat["static"] / 8 - new["pre"]["value"]))
    assert diff < 1.e-12
    return dict(flat_and_no_preference=float(diff))


def rational(n):
    """全部成本为 1/40 的倍数。只给非零概率的 b,c 分支做有理数递推。"""
    if n not in (5, 6):
        raise ValueError("example sizes 5 and 6 only")
    h = 4 if n == 5 else 6
    e = np.array([120, 120, 120, 80, 80, 120][:n])
    m = np.repeat(e[:, None], 2, axis=1)
    if n == 6:
        m[5] = [24, 80]
    l = np.full((n, 2, 2, 8), 120)
    l[:3, :, :, 5] = 28
    l[3, :, 0, :] = 24
    l[3, :, 1, :] = 104
    l[4] = 61
    p = np.zeros(n)
    if n == 6:
        p[5] = .5
    q = np.zeros((n, 2))
    q[3] = .5
    legal = legal_actions(772)
    def f(x):
        return 2 * x / (1 + x)

    events = range(2 if n == 6 else 1)
    winners = []
    exact = []
    for z in events:
        rows = []
        for t in combinations(range(n), 4):
            price = sum(m[i, z] if n == 6 else e[i] for i in range(n) if i not in t)
            means = []
            for c in (0, 1):
                late = sum(l[i, 0, c if i == 3 else 0, legal[:, j]] for j, i in enumerate(t))
                means.append(Q(int(price + late.min()), 40 * n))
            rows.append((sum(map(f, means)) / 2, sum(means) / 2, t))
        rows.sort()
        best, second = rows[:2]
        old = min(rows, key=lambda a: a[1])
        assert best[0] < second[0]
        expected = (0, 1, 2, 3 if z == 0 else 4)
        assert best[2] == expected and old[2] == (0, 1, 2, 4)
        winners.append(dict(b=z, nested=best[2], flat=old[2], gap=str(second[0] - best[0])))
        exact.append(f(best[0]))
    optimum = f(sum(exact) / len(exact))
    out = solve((e / 40, m / 40, l / 40, p, q), h, Rule("harmonic", .5))
    assert abs(out["value"] - float(optimum)) < 1.e-13
    for z in events:
        assert tuple(out["T"][z * 32]) == winners[z]["nested"]
    return dict(n=n, h=h, events=winners, optimum=str(optimum), legal=len(legal))


if __name__ == "__main__":
    report = dict(enumeration=independent(), regression=regress(),
                  first_flip=rational(5), second_flip=rational(6))
    Path("verify.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(report)
