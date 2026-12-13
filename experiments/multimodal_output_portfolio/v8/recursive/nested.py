"""两轮观察的嵌套 NDU。外层裁剪用归一化增量，内层保留完整条件分布。"""
from dataclasses import dataclass
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "control"))
import recourse as rc
import train_exact as tx


@dataclass(frozen=True)
class Rule:
    kind: str
    d: float = .58

    def __post_init__(self):
        if self.kind not in {"power", "harmonic"} or not 0. < self.d <= 1.:
            raise ValueError("unknown rule or invalid discount")

    def moment(self, loss):
        if self.kind == "power":
            return np.exp(tx.GAMMA * loss)
        if np.max(loss) >= 1.8:
            raise ValueError("harmonic terminal utility must be positive")
        return 1. / (1.8 - loss)

    def f(self, x):
        if self.kind == "power":
            return x ** self.d
        return x / (self.d + (1. - self.d) * x)

    def slope(self, x):
        if self.kind == "power":
            return self.d * x ** (self.d - 1.)
        return self.d / (self.d + (1. - self.d) * x) ** 2

    def increment(self, base, delta):
        """(f(base+delta)-f(base))/f'(base)，小增量用稳定计算。"""
        if self.kind == "power":
            return (base / self.d) * np.expm1(self.d * np.log1p(delta / base))
        ratio = (1. - self.d) / (self.d + (1. - self.d) * base)
        return delta / (1. + ratio * delta)

    def utility(self, x):
        if self.kind == "power":
            return -np.log(x) / tx.GAMMA
        return 1. / x


def preference(x):
    # 外生偏好转移。隐藏状态的边缘概率以真实标签为条件。
    y = tx.ACTIONS
    p0 = .5 + .3 * np.tanh(x[:, 0])
    p1 = .1 + .5 * p0[:, None] + .2 * (y[:, 0] + y[:, 1])
    p2 = .1 + .5 * p1 + .2 * (y[:, 2] + y[:, 3])
    return p0, p1, p2


def moments(x, rule, dynamic):
    if not dynamic:
        return np.broadcast_to(rule.moment(tx.LOSS), (len(x), 16, 16))
    pi = preference(x)[2][..., None]
    err = tx.ERR
    delta = .2 * (err[..., 0] - err[..., 3]) + .13 * (err[..., 1] - err[..., 2])
    return pi * rule.moment(tx.LOSS + delta) + (1. - pi) * rule.moment(tx.LOSS - delta)


def law(w, x, truth, rule, dynamic=True):
    """与 control/train_exact.py 同一编码、信号和采样器，只替换终端条件矩。"""
    u = np.tanh(x @ w[:16].reshape(4, 4))
    base = u @ w[16:32].reshape(4, 4)
    sb = np.array([-1., 1.])
    def sensor(vec, left, right):
        angle = .85 * np.tanh(u @ vec)
        score = 2.1 * (np.cos(angle[:, None]) * tx.SIGNS[:, left]
                       + np.sin(angle[:, None]) * tx.SIGNS[:, right])
        return 1. / (1. + np.exp(-sb[:, None] * score[:, None, :]))

    b = truth[:, None, :] * sensor(w[32:36], 0, 1)
    bp = b.sum(-1)
    b = b / bp[..., None]
    c = b[:, :, None, :] * sensor(w[36:40], 3, 2)[:, None, :, :]
    cp = c.sum(-1)
    c = c / cp[..., None]
    step = sb[:, None] * w[40:44]
    mid = base[:, None, :] + step * np.array([1, 0, 0, 0])
    change = step[:, None, :] + sb[:, None] * w[44:48]
    end = base[:, None, None, None, :] + change[:, :, None, :] * tx.CANDIDATES
    matrix = moments(x, rule, dynamic)
    def risk(logits, density):
        weight = np.exp(logits @ tx.ACTIONS.T)
        prob = weight / weight.sum(-1, keepdims=True)
        return (prob * np.einsum("i...t,itj->i...j", density, matrix)).sum(-1)
    return (risk(base, truth), risk(mid, b), risk(end, c[:, :, :, None, :]),
            bp[:, 1], cp[:, :, 1])


def paths(tab, h, cap):
    """为每个四元子集、已知的 b 和尚未观测的 c 生成联合最优掩码后的改变量。"""
    rc.validate(*tab, cap, h)
    e, m, l, p, q = tab
    if min(e.min(), m.min(), l.min()) <= 0:
        raise ValueError("all moments must be positive")
    n = len(e)
    z = rc.bits(4)
    d, w = [], []
    for start in range(0, len(rc.combos(n, 4)), 40):
        a = rc.combos(n, 4)[start:start + 40, None, :]
        before = m[a, z].sum(-1)
        costs = l[a[:, :, None, :], z[:, None, :], z[None, :, :]]
        d.append((rc.late_min(costs, cap) - before[..., None]) / n)
        w.append(rc.product_prob(q[a, z]))
    return np.concatenate(d), np.concatenate(w)


def base_panel(tab, subset, b):
    e, m = tab[:2]
    impact = m[subset[..., None, :], b] - e[subset[..., None, :]]
    return (e.sum() + impact.sum(-1)) / len(e)


def indices(n, subset):
    loc = rc.combos(len(subset), 4)
    lookup = np.full(1 << n, -1, dtype=np.int32)
    lookup[(1 << rc.combos(n, 4)).sum(-1)] = np.arange(len(rc.combos(n, 4)))
    rows = lookup[(1 << subset[loc]).sum(-1)]
    z = rc.bits(len(subset))[:, loc] @ (1 << np.arange(4))
    return rows, z


def root(tab, subset, paths_dw, rule, policy="adaptive"):
    """固定首批的精确值。flat 固定使用忽略嵌套的二次选择，fixed 在 b 前预定 T。"""
    e, m, l, p, q = tab
    d, w = paths_dw
    b = rc.bits(len(subset))
    bp = rc.product_prob(p[subset])
    base = base_panel(tab, subset, b)
    rows, z = indices(len(e), subset)
    delta, mass = d[rows, z], w[rows, z]
    post = (mass * rule.f(base[:, None, None] + delta)).sum(-1)
    if policy == "adaptive":
        winner = post.argmin(-1)
    elif policy == "flat":
        winner = (mass * delta).sum(-1).argmin(-1)
    elif policy == "fixed":
        winner = np.full(len(bp), (bp @ rule.f(post)).argmin(), dtype=int)
    else:
        raise ValueError("unknown policy")
    value = rule.f(bp @ rule.f(post[np.arange(len(bp)), winner]))
    chosen = subset[rc.combos(len(subset), 4)[winner]]
    return dict(value=float(value), S=subset, T=chosen)


def bounds(tab, h, paths_dw, rule):
    """每种首批选择的上下界。若端点外推可能跨过零，改用全局合法最小值截断。"""
    e, m, l, p, q = tab
    n = len(e)
    d, w = paths_dw
    candidates, b = rc.combos(n, h), rc.bits(h)
    lo = (e.sum() + np.sort(m.min(-1) - e)[:h].sum()) / n
    hi = (e.sum() + np.sort(m.max(-1) - e)[-h:].sum()) / n
    smallest = min(e.min(), m.min(), l.min())
    # 对每个 T,b_T，取与其兼容的统一下端点。所有 c 的真实总均值至少为 smallest。
    left = np.maximum(lo, smallest - d.min(-1, keepdims=True))
    if np.any(left > hi + 1.e-11 * (1. + hi)):
        raise ArithmeticError("endpoint inconsistency")
    low = (w * rule.increment(left, d)).sum(-1)
    high = (w * rule.increment(hi, d)).sum(-1)
    wide = -rc.lift(-low, n, h)
    tight = -rc.lift(-high, n, h)
    lower = np.empty(len(candidates))
    upper = np.empty_like(lower)
    for j in range(0, len(candidates), 512):
        sl = slice(j, j + 512)
        s = candidates[sl]
        base = base_panel(tab, s, b)
        bp = rc.product_prob(p[s])
        for out, gain in ((lower, wide), (upper, tight)):
            conditional = rule.f(base) + rule.slope(base) * gain[sl]
            conditional = np.maximum(conditional, rule.f(smallest))
            out[sl] = rule.f((bp * rule.f(conditional)).sum(-1))
    if not (np.isfinite(lower).all() and np.isfinite(upper).all()):
        raise ArithmeticError("non-finite bounds")
    return lower, upper


def solve(tab, h, rule, cap=772, details=False, fixed=False):
    n = len(tab[0])
    dw = paths(tab, h, cap)
    lower, upper = bounds(tab, h, dw, rule)
    tol = 1.e-11 * (1. + upper.max())
    if np.any(lower > upper + tol):
        raise ArithmeticError("reversed bounds")
    subsets = rc.combos(n, h)
    first = int(upper.argmin())
    best = root(tab, subsets[first], dw, rule)
    if not lower[first] - tol <= best["value"] <= upper[first] + tol:
        raise ArithmeticError("invalid witness")
    visited = 1
    for j in lower.argsort(kind="stable"):
        if lower[j] > best["value"] + tol:
            break
        if j == first:
            continue
        alt = root(tab, subsets[j], dw, rule)
        if not lower[j] - tol <= alt["value"] <= upper[j] + tol:
            raise ArithmeticError("bound violation")
        visited += 1
        if alt["value"] < best["value"]:
            best = alt
    best.update(lower=float(lower.min()), upper=float(upper.min()),
                visited=visited, total=len(lower))
    if details:
        best.update(brackets=(lower, upper), dw=dw)
    if fixed:
        # 自适应问题的下界也是预定 T 问题的下界。搜索全部未排除的 S。
        pre = root(tab, best["S"], dw, rule, "fixed")
        count = 1
        for j in lower.argsort(kind="stable"):
            if lower[j] > pre["value"] + tol:
                break
            if np.array_equal(subsets[j], best["S"]):
                continue
            alt = root(tab, subsets[j], dw, rule, "fixed")
            count += 1
            if alt["value"] < pre["value"]:
                pre = alt
        best.update(pre=pre, fixed_visited=count)
    return best
