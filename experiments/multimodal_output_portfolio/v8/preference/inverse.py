"""在已知成本单位下反推连续 OU 的风险指数、事件权重与资源保留价格。"""
from itertools import combinations
from math import erf, exp, expm1, log, log1p, pi, sqrt
from pathlib import Path
import json
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "recursive"))
import coupled as model

if not __debug__:
    raise SystemExit("assertions required")

M, G, TEXT, FULL = 2., 1.4, 1.1, .455
AF = 10. / 32.
A, B = log(G / TEXT), log(M / G)
DGOOD = log(G / FULL)
BARRIERS = (.15, .55, 2.4)
COST = 3.
PRICE, NOISE = .045, .2
TRUE = (1., 2., 1.)
HOLDOUT = .31


def rho(gamma):
    if gamma == 0.:
        return A / B
    return -expm1(-A * gamma) / expm1(B * gamma)


def divide(gamma):
    return exp(-B * gamma) * -expm1(-A * gamma)


def invert(decreasing, y):
    if y >= decreasing(0.):
        return 0.
    if y <= 0.:
        return float("inf")
    lo, hi = 0., 1.
    while decreasing(hi) > y:
        hi *= 2
    for _ in range(70):
        mid = (lo + hi) / 2
        if decreasing(mid) > y:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def integral(a):
    return sqrt(pi / 2) * erf(a / sqrt(2))


def row(a, p):
    u = integral(a)
    return np.array([1., -expm1(-a*a/2) / u, (1. - p) / u])


def H(p):
    return ((1. - AF) * p / (AF * (1. - p)) - 1.) / (1. - p)


def failure(a, gamma, kappa, lam):
    """直接从固定边界的 OU 价值导数和归一化标记核求解，不用线性反演式。"""
    m, g, t = (x**gamma for x in (M, G, TEXT))
    lo, hi = AF, 1.
    for _ in range(80):
        p = (lo + hi) / 2
        b = t + p * (g - t)
        q = ((m - b) / (m - g) - exp(-a*a/2)) / integral(a)
        high = AF * (1. + kappa * (1. + lam*q) * (g - b) / m)
        updated = high / (high + 1. - AF)
        if p < updated:
            lo = p
        else:
            hi = p
    return (lo + hi) / 2


def parameters(x):
    u, v, w = map(float, x)
    if not (u > 1.e-12 and v > 1.e-12 and 0. < w < rho(0.) * v):
        raise ValueError("outside the regular identifiable regime")
    gamma = invert(rho, w / v)
    return gamma, u / divide(gamma), v / u


def estimate(ps):
    mat = np.stack([row(a, p) for a, p in zip(BARRIERS, ps, strict=True)])
    target = np.array([H(p) for p in ps])
    if abs(np.linalg.det(mat)) < 1.e-10:
        raise ValueError("rank deficient design")
    x = np.linalg.solve(mat, target)
    return dict(params=parameters(x), coefficients=x.tolist(),
                determinant=float(np.linalg.det(mat)), condition=float(np.linalg.cond(mat)))


def same_two(ps, gamma):
    mat = [row(a, p) for a, p in zip(BARRIERS[:2], ps[:2])]
    x = [[1., a + b*rho(gamma)] for _, a, b in mat]
    u, v = np.linalg.solve(x, np.array([H(p) for p in ps[:2]]))
    params = gamma, float(u / divide(gamma)), float(v / u)
    assert min(params) > 0.
    values = [failure(a, *params) for a in BARRIERS]
    assert max(abs(p - q) for p, q in zip(ps[:2], values[:2])) < 2.e-14
    return dict(params=params, failure=values)


def region(intervals):
    """求概率长方体在 (u,v,w) 空间的逆像。浮点解顶点，不宣称有理数证书。"""
    rows = []
    for a, (l, h) in zip(BARRIERS, intervals, strict=True):
        l = max(AF, l)
        if h < l or h >= 1.:
            raise ValueError("empty or uninformative interval")
        rows.extend([(-row(a, l), -H(l)), (row(a, h), H(h))])
    rows.extend([(-e, 0.) for e in np.eye(3)])
    rows.append((np.array([0., -rho(0.), 1.]), 0.))
    mat, vec = np.array([r for r, _ in rows]), np.array([b for _, b in rows])
    vertices = []
    for ids in combinations(range(len(rows)), 3):
        sub = mat[list(ids)]
        if abs(np.linalg.det(sub)) < 1.e-12:
            continue
        x = np.linalg.solve(sub, vec[list(ids)])
        if np.max(mat @ x - vec) <= 1.e-10:
            vertices.append(x)
    if not vertices:
        raise ValueError("no feasible vertex")
    u, v, w = np.stack(vertices).T
    if v.min() <= 1.e-10:
        return dict(vertices=len(u), gamma=(0., None), regular=False)
    ratio = w / v
    lo = invert(rho, max(ratio))
    hi = invert(rho, min(ratio))
    return dict(vertices=len(u), gamma=(lo, hi if np.isfinite(hi) else None),
                regular=bool(lo > 0. and np.isfinite(hi)), min_v=float(v.min()))


def sigmoid(x):
    return 1. / (1. + exp(-x))


def logit(p):
    if not 0. < p < 1.:
        raise ValueError("need an interior probability")
    return log(p) - log1p(-p)


def premium(gamma):
    if gamma == 0.:
        return DGOOD / 2.
    return -log1p(.5 * expm1(-gamma * DGOOD)) / gamma


def survey(gamma, price, noise):
    return [sigmoid(A / noise), sigmoid(-COST * price / noise),
            sigmoid(premium(gamma) / noise)]


def questionnaire(ps):
    s, c, risk = map(logit, ps)
    tau = A / s
    if not (tau > 0 and c <= 0 and 0. < risk * tau < premium(0.)):
        raise ValueError("survey estimates at identification boundary")
    return dict(tau=tau, price=-c * tau / COST, gamma=invert(premium, risk*tau))


def survey_interval(intervals):
    s, c, r = [tuple(map(logit, bound)) for bound in intervals]
    if not (s[0] > 0. and c[1] < 0. and r[0] > 0.):
        raise ValueError("response intervals cover weakly identified case")
    lo, hi = A / s[1], A / s[0]
    return dict(tau=(lo, hi), price=(-c[1]*lo/COST, -c[0]*hi/COST),
                gamma=(invert(premium, r[1]*hi), invert(premium, r[0]*lo)))


def sample():
    n, alpha = 262144, .05
    total = 6
    truth = [failure(a, *TRUE) for a in BARRIERS] + survey(TRUE[0], PRICE, NOISE)
    rng = np.random.default_rng(552410)
    counts = [int(rng.binomial(n, p)) for p in truth]
    observed = [k/n for k in counts]
    eps = sqrt(log(2*total/alpha)/(2*n))
    bounds = [(p-eps, p+eps) for p in observed]
    fit = estimate(observed[:3])
    fit_survey = questionnaire(observed[3:])
    observable = region(bounds[:3])
    calibration = survey_interval(bounds[3:])
    assert observable["gamma"][0] <= TRUE[0] <= observable["gamma"][1]
    for key, x in (("gamma", TRUE[0]), ("tau", NOISE), ("price", PRICE)):
        assert calibration[key][0] <= x <= calibration[key][1]
    return dict(seed=552410, count_per_arm=n, alpha=alpha, counts=counts, eps=eps,
                conditional_hits=fit, feedback=fit_survey, hits_interval=observable,
                feedback_interval=calibration,
                scope="six independent binomial counts, hit-conditioned in first three arms")


def budget():
    # γ=1 已在正向求解器中校验。不要把可调价格直接塞进指数成本。
    solver = model.Portfolio(2, 1)
    raw = [solver.solve(0, 0, i, 31*model.R//32) for i in range(5)]
    # W4-W3 > W3-W2 等价于 Z3² > Z2*Z4；直接用整数向外端点。
    assert raw[3][0]**2 > raw[2][1]*raw[4][1]
    midpoint = [log(2*model.S / (l+h)) for l, h in raw]
    marginal = [b-a for a, b in zip(midpoint, midpoint[1:])]
    supports = []
    for b, val in enumerate(midpoint):
        lo = max([0.] + [(midpoint[j]-val)/(j-b) for j in range(b+1, 5)])
        hi = min([(val-midpoint[j])/(b-j) for j in range(b)], default=None)
        supports.append(dict(b=b, low=lo, high=hi, empty=hi is not None and lo > hi))
    choices = []
    for price in (.041, .045, .049):
        selected = int(np.argmax(np.array(midpoint) - price*np.arange(5)))
        assert selected == 2
        choices.append((price, selected))
    return dict(raw=raw, scale=model.S, utility=midpoint, marginal=marginal,
                supports=supports, revealed=choices)


def study():
    assert model.M / model.S == M and 1. - model.ou.P[0] / 32 == AF
    assert [model.emit(i)[0] / model.S for i in (0, 1, 15)] == [G, TEXT, FULL]
    hits = [failure(a, *TRUE) for a in BARRIERS]
    survey_p = survey(TRUE[0], PRICE, NOISE)
    fitted = estimate(hits)
    extra = [same_two(hits, g) for g in (.65, 1.45)]
    assert np.max(np.abs(np.array(fitted["params"]) - TRUE)) < 5.e-12
    assert all(abs(v["failure"][2]-hits[2]) > 1.e-3 for v in extra)
    # 无边界效应时，所有控制上下文共享完全相同的失败率。
    flat = [failure(a, 1., 2., 0.) for a in BARRIERS]
    multiplier = 2.*divide(1.)/divide(1.5)
    alt = [failure(a, 1.5, multiplier, 0.) for a in BARRIERS]
    assert np.max(np.abs(np.array(flat) - alt)) < 1.e-14
    calibrated = questionnaire(survey_p)
    assert max(abs(calibrated[k]-x) for k, x in
               (("gamma", TRUE[0]), ("tau", NOISE), ("price", PRICE))) < 1.e-12
    visits = [exp((1./8)**2/2) * (1.-integral(1./8)/integral(a)) for a in BARRIERS]
    return dict(truth=TRUE, barriers=BARRIERS, conditional_failure=hits, survival_to_mark=visits,
                recovered=fitted, two_barrier_equivalents=extra,
                zero_effect=dict(probability=flat[0], alternative_kappa=multiplier),
                survey=survey_p, survey_fit=calibrated, finite_sample=sample(),
                budget=budget())


if __name__ == "__main__":
    result = study()
    Path(__file__).with_name("inverse.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(result)
