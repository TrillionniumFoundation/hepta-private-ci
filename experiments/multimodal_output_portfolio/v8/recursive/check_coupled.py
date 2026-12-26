"""独立验证耦合反例与 12 组已选策略，不导入主求解器。"""
from decimal import Decimal as D, localcontext
from fractions import Fraction as Q
from functools import cache
from itertools import product
from math import prod
from pathlib import Path
import json

if not __debug__:
    raise SystemExit("assertions required")


def failures():
    # 隐式方程可有三个内点根，即使两个分支始终有正概率。
    def prob(b):
        x = b - 1
        return Q(1, 2) + x + x * (Q(1, 25) - x * x)
    roots = [Q(4, 5), Q(1), Q(6, 5)]
    assert Q(26, 25) - Q(3, 4) > 0
    assert 0 < prob(Q(1, 2)) < prob(Q(3, 2)) < 1
    for b in roots:
        assert Q(1, 2) + prob(b) == b

    # 每个分支都有唯一解，但较坏的后继导致较低的总成本。
    def average(v):
        high = Q(1, 20) + Q(9, 10) * (2 - v)
        return 1 + high * (v - 1)
    assert average(Q(3, 2)) == Q(5, 4) > average(Q(2)) == Q(21, 20)

    # 若较大的边界导数反而降低高成本分支的概率，刻意提前放弃优于光滑拼接。
    z, d, L = Q(1, 10), Q(1, 50), Q(3, 5)
    assert Q(5, 2) * Q(5, 6) > 2  # J(5/2) > 2
    assert 1 + Q(4, 5)**2 / 2 < Q(4, 3)  # J(4/5) < 4/3
    assert Q(5, 6) + Q(1, 2) == Q(4, 3)  # J(1) > 4/3
    assert Q(3, 2) / (Q(4, 5) - Q(4, 5)**3 / 6) < Q(5, 2)
    assert (Q(4, 3) - 1) / z > 3
    ceiling = Q(4, 5) + L * 2 * d / (z - z**3 / 6)
    assert ceiling < Q(6, 5)
    return dict(roots=list(map(str, roots)), reversed="5/4 > 21/20",
                early_upper=str(ceiling), smooth_lower="6/5")


@cache
def U(x):
    # 直接积分 e^{-x²/2} 的 Taylor 级数。这里是独立数值复核，不以此产生严格区间。
    term = total = x
    for n in range(1, 110):
        term *= -x * x / (2 * n)
        total += term / (2 * n + 1)
        if abs(term) < D("1e-50"):
            break
    return total


@cache
def terminal(ready):
    # 直接遍历就绪头可交付子集。
    options = []
    for flags in product(range(2), repeat=4):
        if any(f and not (ready & (1 << i)) for i, f in enumerate(flags)):
            continue
        if flags[0] != ready & 1:
            continue
        t, a, i, v = flags
        options.append(1400 - 300*t - 140*a - 145*i - 165*v - 145*a*v - 50*t*i
                       + 90*a*i*(1-v))
    return D(min(options)) / 1000


def replay(k, lam, r, first, plan):
    @cache
    def future(ready, fatigue, rest):
        scores = [terminal(ready)]
        if isinstance(rest, tuple):
            pairs = ((m, rest[i+1:]) for i, m in enumerate(rest))
        else:
            pairs = ((m, rest-m.bit_count()) for m in range(1, 16) if m.bit_count() <= rest)
        for probe, suffix in pairs:
            scores.append(leg(ready, fatigue, probe, suffix)[0])
        return min(scores)

    @cache
    def leg(ready, fatigue, mask, rest):
        g = terminal(ready)
        L = 2 - g
        d = D(4 + 2 * (mask.bit_count() - 1) + fatigue) / 32
        atoms = []
        for j in range(16):
            if j & ~mask:
                continue
            weight = prod(p if j & (1 << i) else 32 - p
                          for i, p in enumerate((22, 19, 21, 18)) if mask & (1 << i))
            after = 2 - r * (2 - future(ready | j, 0 if j else 2, rest))
            atoms.append((weight, min(terminal(ready | j), after)))
        left, right = D(0), D(3)
        for _ in range(90):
            z = (left + right) / 2
            b = 2 - L * ((-z*z / 2).exp() + z * U(z))
            weights = [w * (1 + k * (1 + lam*z) * max(0, v - b) / 2) for w, v in atoms]
            mean = sum(w * pair[1] for w, pair in zip(weights, atoms)) / sum(weights)
            if mean < b:
                left = z
            else:
                right = z
        value = g if z <= d else 2 - (d*d/2).exp() * (2 - b - L * z * U(d))
        return value, b, z

    value, b, z = leg(0, 0, first, 4 - first.bit_count())
    fixed = future(0, 0, tuple(plan))
    return dict(adaptive=value, B=b, z=z, fixed=fixed)


def check():
    data = json.loads(Path(__file__).with_name("coupled.json").read_text())
    count = 0
    with localcontext() as ctx:
        ctx.prec = 60
        for key, report in data["experiment"].items():
            k, lam = map(int, key.split("_"))
            t = report["threshold"]
            assert t["other_at_cut"][0] > t["once"][1]
            assert t["partial_at_cut"][1] < min(t["once"][0], t["other_at_one"][0])
            for crossing in (t["adaptive"], t.get("pre")):
                if crossing is None:
                    continue
                assert 0 < crossing["right"] - crossing["left"] <= 2
                assert crossing["above"] > t["once"][1] and crossing["below"] < t["once"][0]
            for row in report["cases"]:
                assert row["count"] == 756 and row["fixed"][1] < row["runner_lower"]
                r = D(row["retention"]) / data["survival_scale"]
                alt = replay(k, lam, r, row["first"], row["selected"])
                for name, value in alt.items():
                    scale = data["z_scale"] if name == "z" else data["cost_scale"]
                    low, high = row[name]
                    assert low <= value * scale <= high, (key, name, low, value * scale, high)
                assert (alt["fixed"] - alt["adaptive"]) * 10**9 >= (
                    row["strict_lower_nano"] * alt["fixed"])
                count += 1
    return count


if __name__ == "__main__":
    print(failures())
    print("independent policy replays", check())
