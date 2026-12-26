"""事件核依赖首达前的 Y、Brownian Z 与每个标记创新。整数符号证明双边界。"""
from functools import cache
from math import erf, exp, floor, pi, sqrt
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "theory"))
import ou_portfolio as ou
from ou_portfolio import D, R, S, H, M, ceil_div, emit, outcomes, moves

if not __debug__:
    raise SystemExit("assertions required")


def sign_at(z, g, atoms, kappa, lam, upper):
    """对 z/D 给出隐式方程左侧的整数上下界，公分母严格为正。"""
    j = ou.j(z)[int(upper)]
    residual = 0
    for weight, value in atoms:
        x = (value - M) * H + (M - g) * j
        residual += weight * (x * (M * H * D) + kappa * (D + lam * z) * max(x, 0)**2)
    return residual


def guess(g, atoms, kappa, lam):
    """浮点运算只提供候选根。"""
    left, right = 0., 3.
    data = [(weight, cost / S) for weight, cost in atoms]
    for _ in range(54):
        mid = (left + right) / 2.
        j = exp(-mid * mid / 2.) + mid * sqrt(pi / 2.) * erf(mid / sqrt(2.))
        b = (M - (M - g) * j) / S
        coef = kappa * (1. + lam * mid) / (M / S)
        f = sum(w * (v - b + coef * max(v - b, 0.)**2) for w, v in data)
        if f > 0.:
            right = mid
        else:
            left = mid
    return floor((left + right) * D / 2.)


@cache
def implicit(g, atoms, kappa, lam):
    assert isinstance(kappa, int) and isinstance(lam, int) and min(kappa, lam) >= 0
    assert atoms and all(0 < value <= g and w > 0 for w, value in atoms)
    if atoms[0][1] == atoms[-1][1] == g:
        assert all(v == g for _, v in atoms)
        return g, g, 0, 0
    mid = guess(g, atoms, kappa, lam)
    width = 8
    while True:
        left, right = max(0, mid - width), min(3 * D, mid + width)
        if sign_at(left, g, atoms, kappa, lam, True) <= 0 and (
                sign_at(right, g, atoms, kappa, lam, False) >= 0):
            break
        width *= 2
        if width > 8 * D:
            raise ArithmeticError("unable to certify boundary root")
    lo = max(atoms[0][1], M - ceil_div((M - g) * ou.j(right)[1], H))
    hi = min(atoms[-1][1], M - (M - g) * ou.j(left)[0] // H)
    assert 0 < lo <= hi <= g
    return lo, hi, left, right


def merge(atoms):
    grouped = {}
    for weight, value in atoms:
        grouped[value] = grouped.get(value, 0) + weight
    return tuple((weight, value) for value, weight in sorted(grouped.items()))


class Portfolio:
    def __init__(self, kappa, lam):
        self.kappa = kappa
        self.lam = lam

    @cache
    def solve(self, ready, fatigue, program, survival):
        g = emit(ready)[0]
        return ou.best([(g, g)] + [self.leg(m, ready, fatigue, rest, survival)
                                   for m, rest in moves(program)])

    @cache
    def edge(self, mask, ready, rest, survival):
        low, high = [], []
        for weight, s, h in outcomes(mask, ready)[0]:
            g = emit(s)[0]
            a, b = self.solve(s, h, rest, survival)
            low.append((weight, min(g, M - ceil_div((M - a) * survival, R))))
            high.append((weight, min(g, M - (M - b) * survival // R)))
        g = emit(ready)[0]
        a = implicit(g, merge(low), self.kappa, self.lam)
        b = implicit(g, merge(high), self.kappa, self.lam)
        assert 0 < a[0] <= b[1] <= g and 0 <= b[2] <= a[3]
        return a[0], b[1], b[2], a[3]

    @cache
    def leg(self, mask, ready, fatigue, rest, survival):
        a, b, _, _ = self.edge(mask, ready, rest, survival)
        g = emit(ready)[0]
        d = ou.distance(mask, fatigue)
        return ou.solve_leg(g, a, d)[0], ou.solve_leg(g, b, d)[1]

    def compare(self, budget, survival):
        sched = {p: self.solve(0, 0, p, survival) for p in ou.schedules(budget)}
        fixed = ou.best(list(sched.values()))
        picked = min(sched, key=lambda p: sched[p][1])
        runner = min(a for p, (a, _) in sched.items() if p != picked)
        assert sched[picked][1] < runner
        adaptive = self.solve(0, 0, budget, survival)
        options = [(m, rest) for m, rest in moves(budget)
                   if self.leg(m, 0, 0, rest, survival)[0] <= adaptive[1]]
        assert adaptive[1] < emit(0)[0] and len(options) == 1
        mask, rest = options[0]
        edge = self.edge(mask, 0, rest, survival)
        nano = max(0, 10**9 * (fixed[0] - adaptive[1]) // fixed[0])
        return dict(retention=survival, fixed=fixed, selected=picked, count=len(sched),
                    runner_lower=runner,
                    adaptive=adaptive, first=mask, B=edge[:2], z=edge[2:],
                    strict_lower_nano=nano)

    def threshold(self, budget):
        assert budget == 4
        once = (15,)
        v = self.solve(0, 0, once, R)
        schedules = [p for p in ou.schedules(budget) if p != once]
        cutoff = 31 * R // 32
        rest = {p: self.solve(0, 0, p, R) for p in schedules}
        candidates = [p for p, cost in rest.items() if cost[0] <= v[1]]
        others_at_cut = ou.best([self.solve(0, 0, p, cutoff) for p in schedules])
        others_at_one = ou.best(list(rest.values()))

        def partial(r):
            return ou.best([self.leg(m, 0, 0, k, r) for m, k in moves(budget) if k])

        # 左半区预排只有一次性 15 最优，右半区反馈严格优于所有预排。
        assert others_at_cut[0] > v[1]
        assert partial(cutoff)[1] < min(v[0], others_at_one[0])

        def crossing(cost, left, right):
            assert cost(left)[0] > v[1] and cost(right)[1] < v[0]
            while right - left > 1:
                mid = (left + right) // 2
                if cost(mid)[0] > v[1]:
                    left = mid
                elif cost(mid)[1] < v[0]:
                    right = mid
                else:
                    width = 1
                    while not (cost(max(left, mid - width))[0] > v[1] and
                               cost(min(right, mid + width))[1] < v[0]):
                        width *= 2
                        assert width <= 16
                    left, right = max(left, mid - width), min(right, mid + width)
                    break
            return dict(left=left, right=right, above=cost(left)[0], below=cost(right)[1])

        out = dict(once=v, other_at_one=others_at_one, other_at_cut=others_at_cut,
                   partial_at_cut=partial(cutoff), cut=cutoff,
                   adaptive=crossing(partial, 0, cutoff), competitive=candidates)
        if candidates:
            def committed(r):
                return ou.best([self.solve(0, 0, p, r) for p in candidates])
            out["pre"] = crossing(committed, cutoff, R)
        return out


def experiments():
    out = {}
    for kappa, lam in ((0, 0), (2, 0), (2, 1), (6, 1)):
        engine = Portfolio(kappa, lam)
        rows = [engine.compare(4, r * R // 32) for r in (30, 31, 32)]
        if kappa == 0:
            for row in rows:
                a, b = ou.solve(0, 0, 4, row["retention"])
                x, y = row["adaptive"]
                assert max(a, x) <= min(b, y)
        threshold = engine.threshold(4)
        out[f"{kappa}_{lam}"] = dict(cases=rows, threshold=threshold)
        print(kappa, lam, threshold, flush=True)
    return dict(cost_scale=S, z_scale=D, survival_scale=R, experiment=out)


if __name__ == "__main__":
    results = experiments()
    Path("coupled.json").write_text(json.dumps(results, indent=2) + "\n")
