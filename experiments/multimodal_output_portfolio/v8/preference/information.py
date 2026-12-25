"""有界交付效用的最优彩票、任意自适应询问下界与近下界可实行检验。"""
from math import ceil, cosh, exp, expm1, log, log1p, tanh
from pathlib import Path
import json
import numpy as np
from inverse import COST, DGOOD, NOISE, sigmoid

ALPHA = .05
THRESHOLD = log((1. - ALPHA)/ALPHA)


def gap(gamma, p):
    """相对默认交付，概率 p 给四路完成，概率 1-p 给默认交付。"""
    return -log1p(p * expm1(-DGOOD*gamma)) / gamma


def best_lottery(g0, g1):
    if not 0. < g0 < g1:
        raise ValueError("two ordered positive risk levels required")
    a = -expm1(-g0 * DGOOD)
    b = -expm1(-g1 * DGOOD)
    p = (g1*a - g0*b) / ((g1-g0)*a*b)
    assert 0. < p < 1.
    first, second = gap(g0, p), gap(g1, p)
    return p, first - second, .5*(first + second)


def bernoulli_kl_max(width):
    a = -expm1(-width)
    return width/a - 1. + log(a/width)


def linear_system(h, prob):
    """用吸收链的三对角方程复核误判概率和期望长度。"""
    n = 2*h - 1
    q = 1. - prob
    diag = np.ones(n)
    rhs = np.zeros((n, 2))
    rhs[0, 0] = q
    rhs[:, 1] = 1.
    for j in range(1, n):
        scale = q / diag[j-1]
        diag[j] -= scale * prob
        rhs[j] += scale * rhs[j-1]
    rhs[-1] /= diag[-1]
    for j in reversed(range(n-1)):
        rhs[j] = (rhs[j] + prob * rhs[j+1]) / diag[j]
    return tuple(float(x) for x in rhs[h-1])


def walk(step):
    """对称简单双假设试验，每个有效回答增加或减少 step 的对数似然比。"""
    h = ceil(THRESHOLD / step)
    wrong = sigmoid(-step * h)
    expected = h * tanh(h*step/2.) / tanh(step/2.)
    check = linear_system(h, sigmoid(step))
    assert abs(wrong - check[0]) < 1.e-8 and abs(expected-check[1]) < 1.e-7 * expected
    assert wrong <= ALPHA and sigmoid(-step*(h-1)) > ALPHA
    return dict(h=h, error=wrong, expected=expected)


def plans(separation):
    width = separation/NOISE
    information = bernoulli_kl_max(width)
    assert 0. < information <= width*width/8. + 1.e-13
    lower = (1.-2.*ALPHA)*THRESHOLD / information
    direct = walk(width/2.)
    assert direct["expected"] >= lower
    direct["ratio"] = direct["expected"] / lower
    paired = walk(width)
    for bias in (0., 1., 2.):
        a, b = sigmoid(bias + width/2.), sigmoid(bias - width/2.)
        keep = cosh(width/2.)/(cosh(bias)+cosh(width/2.))
        assert abs(keep - (a*(1.-b) + b*(1.-a))) < 1.e-14
        assert abs(a*(1.-b) / keep - sigmoid(width)) < 1.e-14
        paired[f"raw_bias_{int(bias)}"] = 2*paired["expected"]/keep
    return dict(max_utility_gap=separation, logit_gap=width, kl=information,
                lower=lower, direct=direct, paired=paired)


def checks():
    rng = np.random.default_rng(78540)
    worst = 0.
    for _ in range(2000):
        g0 = rng.uniform(.06, 2.)
        g1 = g0 + rng.uniform(.05, 2.)
        p, opt, _ = best_lottery(g0, g1)
        outcomes = rng.uniform(0., DGOOD, 16)
        weight = rng.dirichlet(np.ones(len(outcomes)))
        def utility(g):
            return -log(weight @ np.exp(-g*outcomes)) / g
        x = utility(g0) - utility(g1)
        assert -1.e-12 <= x <= opt + 1.e-12
        worst = max(worst, float(x - opt))
        for test_p in (p/2, (1.+p)/2, .5):
            assert gap(g0, test_p)-gap(g1, test_p) < opt + 1.e-12
    return dict(trials=2000, max_violation=worst)


def run():
    table = []
    for g0, g1 in ((.65, 1.45), (.9, 1.1), (.99, 1.01)):
        p, diff, offset = best_lottery(g0, g1)
        equal = gap(g0, .5)-gap(g1, .5)
        table.append(dict(target="gamma", pair=[g0, g1], p=p, offset=offset,
                          half_lower=plans(equal)["lower"], **plans(diff)))
    for p0, p1 in ((.041, .049), (.038, .041)):
        table.append(dict(target="price", pair=[p0, p1], offset=.5*COST*(p0+p1),
                          **plans(COST*(p1-p0))))
    return dict(alpha=ALPHA, noise=NOISE, width=DGOOD, resource_gap=COST,
                rows=table, check=checks())


if __name__ == "__main__":
    result = run()
    Path(__file__).with_suffix(".json").write_text(
        json.dumps(result, allow_nan=False, indent=2) + "\n")
    for row in result["rows"]:
        print(row["target"], row["pair"], row.get("p"), row["lower"],
              row.get("half_lower"), row["direct"], row["paired"]["raw_bias_1"])
