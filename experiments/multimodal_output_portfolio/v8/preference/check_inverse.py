"""反例、识别边界、预算支撑价格和跨情境设计的独立检查。"""
from fractions import Fraction as Q
from itertools import product
import json
from pathlib import Path
import inverse as inv
from design import Context, possible, bound_gamma

if not __debug__:
    raise SystemExit("assertions required")

HERE = Path(__file__).resolve().parent


def log_ratio(x):
    assert x > 1
    t = (x - 1) / (x + 1)
    n = 20
    low = 2 * sum(t**(2*i+1)/(2*i+1) for i in range(n))
    high = low + 2*t**(2*n+1) / ((2*n+1)*(1-t*t))
    return low, high


def budget():
    data = json.loads((HERE / "inverse.json").read_text())["budget"]
    rerun = json.loads(json.dumps(inv.budget()))
    assert data["raw"] == rerun["raw"] and data["scale"] == rerun["scale"]
    assert max(abs(x-y) for x, y in zip(data["utility"], rerun["utility"])) < 1.e-12
    z = [tuple(Q(k, data["scale"]) for k in pair) for pair in data["raw"]]
    a = z[3][0]
    assert a*a > z[2][1]*z[4][1]
    assert 2*a > z[2][1]+z[4][1]

    def slope(i, j):
        lo = log_ratio(z[i][0] / z[j][1])[0]
        hi = log_ratio(z[i][1] / z[j][0])[1]
        return lo/(j-i), hi/(j-i)

    after = [slope(2, j) for j in (3, 4)]
    before = [slope(j, 2) for j in (0, 1)]
    assert after[1][0] > after[0][1] and before[1][1] < before[0][0]
    assert after[1][1] < Q(41, 1000) < Q(49, 1000) < before[1][0]
    # 以同一斜率支撑效用曲线的 2 和 4。指数成本曲线另算。
    price = after[1]
    mu = (z[2][0]-z[4][1])/2, (z[2][1]-z[4][0])/2
    for j in (0, 1, 3):
        gap_lower = z[j][0] - z[2][1] + (j-2)*(mu[1] if j < 2 else mu[0])
        assert gap_lower > 0
    envelope = ((z[2][0]+z[4][0])/2, (z[2][1]+z[4][1])/2)
    realized = (mu[0]/envelope[1], mu[1]/envelope[0])
    # 给出向外截断的小数端点。
    scale = 10**12
    def ticks(pair):
        return int(pair[0]*scale), -int((-pair[1]*scale)//1)
    return dict(scale=scale, reserve_lower=ticks(price), reserve_upper=ticks(before[1]),
                moment_multiplier=ticks(mu), utility_multiplier=ticks(realized))


def checks():
    count = 0
    for g, k, l in product((.15, .65, 1., 1.8, 3.), (.5, 2., 6.), (.3, 1., 2.5)):
        pred = [inv.failure(a, g, k, l) for a in inv.BARRIERS]
        est = inv.estimate(pred)["params"]
        assert max(abs(x-y) for x, y in zip((g, k, l), est)) < 1.e-8
        q = inv.questionnaire(inv.survey(g, inv.PRICE, inv.NOISE))
        assert abs(q["gamma"]-g) < 1.e-10
        rows = []
        for state, a in product((0, 14), inv.BARRIERS):
            ctx = Context(state, a)
            p = ctx.probability(g, k, l)
            rows.append((ctx, p-1.e-6, p+1.e-6))
        assert possible(rows, g, g) and bound_gamma(rows) > g
        count += 1
    for probabilities in ([.3, .3, .3], [inv.AF]*3,
                          [inv.failure(a, 1., 2., 0.) for a in inv.BARRIERS]):
        try:
            inv.estimate(probabilities)
        except ValueError:
            pass
        else:
            raise AssertionError("should reject weak or invalid identification")
    # 核对保留的第四个边界，随后故意将其设为不一致概率。
    rows = []
    for a in inv.BARRIERS + (inv.HOLDOUT,):
        p = inv.failure(a, *inv.TRUE)
        rows.append((Context(0, a), p-1.e-9, p+1.e-9))
    assert possible(rows, 1., 1.)
    rows[-1] = Context(0, inv.HOLDOUT), .70, .71
    assert not possible(rows, .95, 1.05)
    return count


if __name__ == "__main__":
    summary = dict(price=budget(), recovered_cases=checks())
    Path(__file__).with_name("checks.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(summary)
