"""固定总首达次数。用另一个已就绪掩码与原三个放弃边界交叉，反演风险区间。"""
from dataclasses import dataclass
from math import exp, expm1, log, sqrt
from pathlib import Path
import json
import numpy as np
from inverse import BARRIERS, TRUE, model, H, AF, integral, region, failure


@dataclass(frozen=True)
class Context:
    ready: int
    barrier: float

    def __post_init__(self):
        assert self.ready in (0, 14) and self.barrier > .125

    @property
    def a(self):
        return log(model.emit(self.ready)[0] / model.emit(self.ready | 1)[0])

    @property
    def b(self):
        return log(model.M / model.emit(self.ready)[0])

    def slope(self, gamma):
        # (g^γ-t^γ)/(γ M^γ)，取 γ 向零的连续极限。
        if gamma == 0.:
            return self.a
        return -expm1(-self.a*gamma) * exp(-self.b*gamma) / gamma

    def derivative(self, gamma, p):
        ratio = self.a / self.b if gamma == 0. else (
            -expm1(-self.a*gamma) / expm1(self.b*gamma))
        a = self.barrier
        return (-expm1(-a*a/2)+(1.-p)*ratio) / integral(a)

    def probability(self, gamma, kappa, lam):
        lo, hi = AF, 1.
        for _ in range(72):
            p = (lo + hi) / 2
            expected = kappa * gamma * self.slope(gamma) * (1.+lam*self.derivative(gamma, p))
            if H(p) < expected:
                lo = p
            else:
                hi = p
        return (lo + hi) / 2


def bound_gamma(rows):
    # 14 相比 0 有 b14>b0。高风险下 H14/H0 按指数衰减。
    candidates = []
    for t0, _, h in rows:
        if t0.ready != 0:
            continue
        for t1, l, _ in rows:
            if t1.ready != 14 or l <= AF:
                continue
            scale = max(1., t1.a / t0.a)
            effect = max(1., t1.derivative(0., l) * integral(t0.barrier)
                         / -expm1(-t0.barrier**2/2))
            candidates.append(log(scale * effect * H(h) / H(l)) / (t1.b - t0.b))
    if not candidates:
        raise ValueError("need a positive lower probability gap")
    return min(candidates)


def possible(rows, left, right):
    """投影到 γ 区间，以松弛后的上下半平面排除整体不可行区间。"""
    lower, upper = [(0., 0.)], []
    for ctx, low, high in rows:
        lower.append((H(low)/ctx.slope(left), ctx.derivative(left, low)))
        upper.append((H(high)/ctx.slope(right), ctx.derivative(right, high)))
    # 要求 max_i L_i−ηq_i <= min_j U_j−ηr_j，η=γκλ 非负。
    lo, hi = 0., float("inf")
    for L, q in lower:
        for U, r in upper:
            d = r - q
            rhs = U - L + 1.e-12*(1.+abs(L)+abs(U))
            if d == 0.:
                if rhs < 0.:
                    return False
            elif d < 0.:
                lo = max(lo, rhs / d)
            else:
                hi = min(hi, rhs / d)
    return lo <= hi


def project(rows, cap, tol=1.e-5):
    if cap <= 0. or not np.isfinite(cap):
        raise ValueError("no finite positive initial bracket")
    # 只需外包络两端。两次定向深度优先搜索，避免遍历全部保留的内点。
    count = 0
    def endpoint(sign):
        nonlocal count
        stack = [(0., cap)]
        while stack:
            a, b = stack.pop()
            count += 1
            if not possible(rows, a, b):
                continue
            if b - a <= tol:
                return a if sign == -1 else b
            mid = .5*(a+b)
            halves = [(a, mid), (mid, b)]
            stack.extend(halves[::-1] if sign == -1 else halves)
        raise ValueError("no feasible cells")
    left = endpoint(-1)
    right = endpoint(1)
    return dict(gamma=[left, right], evaluated=count, initial_cap=cap, tolerance=tol)


def experiment():
    n = 3 * 262144
    rng = np.random.default_rng(60231)
    risk = .05
    schemes = []
    for ready in ((0,), (0, 14)):
        contexts = [Context(s, a) for s in ready for a in BARRIERS]
        arm_n = n // len(contexts)
        assert arm_n * len(contexts) == n
        eps = sqrt(log(2 * 9 / risk)/(2*arm_n))
        counts = []
        rows = []
        truth = []
        expected_starts = 0.
        for ctx in contexts:
            prob = ctx.probability(*TRUE)
            if ctx.ready == 0:
                assert abs(prob - failure(ctx.barrier, *TRUE)) < 1.e-13
            count = int(rng.binomial(arm_n, prob))
            center = count / arm_n
            rows.append((ctx, max(AF, center-eps), center+eps))
            truth.append(prob)
            counts.append(count)
            expected_starts += arm_n/(exp(.125**2/2)*(1.-integral(.125)/integral(ctx.barrier)))
        if len(ready) == 1:
            reference = region([(l, h) for _, l, h in rows])
            cap = reference["gamma"][1]
            if cap is None:
                raise ValueError("no finite baseline bound")
            cap = cap + 1.e-6
        else:
            cap = bound_gamma(rows) + 1.e-6
        interval = project(rows, cap)
        assert interval["gamma"][0] <= TRUE[0] <= interval["gamma"][1]
        assert possible(rows, TRUE[0], TRUE[0])
        schemes.append(dict(ready=ready, n_per_context=arm_n, analytical=truth, counts=counts,
                            eps=eps, expected_starts=expected_starts, bounds=interval))
    return dict(total_hits_per_scheme=n, alpha=risk, seed=60231, schemes=schemes)


if __name__ == "__main__":
    records = experiment()
    Path(__file__).with_name("design.json").write_text(
        json.dumps(records, indent=2, allow_nan=False) + "\n")
    print(records)
