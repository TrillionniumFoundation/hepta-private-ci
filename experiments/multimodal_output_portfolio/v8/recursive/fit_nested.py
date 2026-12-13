"""在完整反馈策略上求训练梯度。用保留两层观察概率的反向传播检验 48 个坐标。"""
import numpy as np
from nested import Rule, law, solve, rc, tx


def product_partial(prob, events, j):
    keep = np.arange(prob.shape[-1]) != j
    others = np.where(events[:, keep], prob[..., None, keep],
                      1. - prob[..., None, keep]).prod(-1)
    return others * (2 * events[:, j] - 1)


def backward(tab, sol, rule, cap=772):
    e, m, l, p, q = tab
    s, t = sol["S"], sol["T"]
    b = rc.bits(len(s))
    c = rc.bits(4)
    loc = np.searchsorted(s, t)
    if not np.array_equal(s[loc], t):
        raise ValueError("invalid continuation")
    z = np.take_along_axis(b, loc, axis=-1)
    bp = rc.product_prob(p[s])
    cq = q[t, z]
    cp = rc.product_prob(cq)
    outside = np.ones(len(e), dtype=bool)
    outside[s] = False
    stop = np.ones_like(b, dtype=bool)
    np.put_along_axis(stop, loc, False, axis=-1)
    early = e[outside].sum() + (m[s, b] * stop).sum(-1)
    rows = t[:, None, :]
    obs = z[:, None, :]
    costs = l[rows, obs, c]
    actions = np.concatenate([rc.late_actions(costs[j:j + 16], cap)
                              for j in range(0, len(b), 16)])
    late = np.take_along_axis(costs, actions[..., None], axis=-1)[..., 0].sum(-1)
    x2 = (late + early[:, None]) / len(e)
    y2 = rule.f(x2)
    x1 = (cp * y2).sum(-1)
    y1 = rule.f(x1)
    x0 = bp @ y1
    if not np.isclose(rule.f(x0), sol["value"], rtol=1.e-12, atol=1.e-13):
        raise ArithmeticError("active policy replay")
    r0 = rule.slope(x0)
    r1 = r0 * bp * rule.slope(x1)
    r2 = r1[:, None] * cp * rule.slope(x2) / len(e)
    de = r2.sum() * outside
    dm, dl, dp, dq = (np.zeros_like(x) for x in (m, l, p, q))
    np.add.at(dm, (s, b), stop * r2.sum(-1, keepdims=True))
    np.add.at(dl, (rows, obs, c, actions), r2[..., None])
    for j, i in enumerate(s):
        dp[i] = r0 * (product_partial(p[s], b, j) @ y1)
    for j in range(4):
        part = r1 * (product_partial(cq, c, j) * y2).sum(-1)
        np.add.at(dq, (t[:, j], z[:, j]), part)
    return de, dm, dl, dp, dq


def evaluate(w, data, h, rule, grad=False, cap=772):
    tab = law(w, *data, rule)
    sol = solve(tab, h, rule, cap)
    val = sol["value"]
    loss = -rule.utility(val)
    if not grad:
        return float(loss)
    ds = backward(tab, sol, rule, cap)
    rows = []
    for j in range(len(w)):
        v = w.astype(complex)
        v[j] += 1.e-22j
        outputs = law(v, *data, rule)
        rows.append([np.sum(d * x.imag) / 1.e-22 for d, x in zip(ds, outputs)])
    scale = 1. / (tx.GAMMA * val) if rule.kind == "power" else 1. / val ** 2
    return float(loss), scale * np.array(rows)


def initial(seed):
    w = np.random.default_rng(seed).normal(0, .35, 48)
    w[40:44] = [.7, .1, 0., 0.]
    w[44:48] = [0., 0., .25, .9]
    return w


def train(seed, rule, steps=48):
    w = initial(seed)
    mm = vv = 0.
    for k in range(1, steps + 1):
        _, parts = evaluate(w, tx.population(8, seed + 10 * k), 5, rule, True)
        g = parts.sum(-1)
        mm = .9 * mm + .1 * g
        vv = .99 * vv + .01 * g * g
        w -= .06 * (mm / (1. - .9**k)) / (np.sqrt(vv / (1. - .99**k)) + 1.e-7)
    return w
