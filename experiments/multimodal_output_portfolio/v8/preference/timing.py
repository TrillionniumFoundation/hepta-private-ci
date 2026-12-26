"""相同终端分布、不同信息时机。识别折现，区分调和与熵的嵌套递归。"""
from math import expm1, log1p, sqrt
from pathlib import Path
import json
import numpy as np
from inverse import DGOOD as D, NOISE, sigmoid, logit, invert
from information import bernoulli_kl_max, THRESHOLD, ALPHA, walk

P = .5


def entropy(gamma, p):
    if gamma == 0.:
        return p * D
    return -log1p(p * expm1(-gamma * D)) / gamma


def harmonic(level, p):
    return level * p * D / (level + (1.-p)*D)


def observations(kind, parameter, discount, tau, p=P):
    if kind == "entropy":
        late = entropy(parameter, p)
        early = entropy(discount*parameter, p)
    elif kind == "harmonic":
        late = harmonic(parameter, p)
        early = harmonic(parameter+(1.-discount)/discount, p)
    else:
        raise ValueError("unknown family")
    return [sigmoid(discount**2 * x / tau) for x in (D, late, early)]


def recover(kind, responses, p=P):
    base, late, early = map(logit, responses)
    l, e = D * late / base, D * early / base
    if not 0. < l <= e < p*D or base <= 0.:
        raise ValueError("outside positive discounted family")
    if kind == "entropy":
        g = invert(lambda x: entropy(x, p), l)
        gd = invert(lambda x: entropy(x, p), e)
        d = gd/g
        return dict(parameter=g, discount=d, tau=d*d*D/base)
    if kind != "harmonic":
        raise ValueError("unknown family")
    a = l*(1.-p)*D / (p*D-l)
    shifted = e*(1.-p)*D / (p*D-e)
    d = 1./(1.+shifted-a)
    return dict(parameter=a, discount=d, tau=d*d*D/base)


def contrast(gamma, level):
    """在两模型已经吻合一个内点 p 后，最大化另一个晚揭示问题的效用差。"""
    s = -expm1(-gamma*D)
    c = gamma * level * D * (level+D)
    a = s * D**2
    b = s * (c - 2*D*(level+D))
    z = s * (level+D)**2 - c
    delta = b*b-4*a*z
    if delta <= 0.:
        raise ArithmeticError("unseparated roots")
    candidates = [(-b+t*sqrt(delta))/(2*a) for t in (-1., 1.)]
    assert 0. < candidates[0] < P < candidates[1] < 1.
    diff = lambda p: abs(entropy(gamma, p) - harmonic(level, p))
    choice = max(candidates, key=diff)
    return dict(roots=candidates, p=choice, gap=diff(choice))


def current_credit(first, second, deterministic_logit):
    # 选择四头完成 vs 默认交付。给默认选项当期确定补偿，非随机彩票里的补贴。
    a, b = 1./first["tau"], 1./second["tau"]
    credit = 2.*deterministic_logit / (a+b)
    left, right = deterministic_logit - a*credit, deterministic_logit - b*credit
    assert abs(left + right) < 1.e-12
    return dict(credit=credit, probability=[sigmoid(left), sigmoid(right)],
                logit_gap=abs(left-right), centered_walk=walk(abs(left)))


def literal(kind, par, d, tau, p):
    # 不依赖闭式解，按各层的条件确定性等价逐层求解。
    r = 0. if kind == "entropy" else 1.-d
    base = 0. if kind == "entropy" else par
    def one(x, y, prob=p):
        if kind == "entropy":
            return r - d*np.log((1-prob)*np.exp(-par*x)+prob*np.exp(-par*y))/par
        return r + d/((1-prob)/x+prob/y)
    bad = one(base,base)
    good = one(base+D,base+D)
    blind = one(base,base+D)
    zero = one(bad,bad)
    return [sigmoid((x-zero)/tau) for x in (one(good,good), one(blind,blind), one(bad,good))]


def benchmark():
    truth = dict(parameter=1., discount=.58, tau=NOISE)
    observed = observations("entropy", **truth)
    same = recover("harmonic", observed)
    back = recover("entropy", observed)
    assert max(abs(back[k] - truth[k]) for k in truth) < 1.e-11
    assert max(abs(a-b) for a, b in zip(observed, observations("harmonic", **same))) < 1.e-12
    test = contrast(truth["parameter"], same["parameter"])
    p = test["p"]
    trial_e = observations("entropy", **truth, p=p)[1]
    trial_h = observations("harmonic", **same, p=p)[1]
    w = test["gap"] * truth["discount"]**2 / truth["tau"]
    assert abs(w - abs(logit(trial_e)-logit(trial_h))) < 1.e-13
    low = (1.-2*ALPHA)*THRESHOLD / bernoulli_kl_max(w)
    direct = walk(w/2.)
    assert direct["expected"] > low
    shift = .5*(entropy(truth["parameter"], p)+harmonic(same["parameter"], p))
    credit = current_credit(truth, same, logit(observed[0]))
    return dict(entropy=truth, shared=observed, matched_harmonic=same,
                immediate=credit, sure_final=shift,
                fourth=test, unshifted=[trial_e, trial_h], logit_gap=w,
                fixed_probability_lower=low, centered_walk=direct)


def checks():
    rng = np.random.default_rng(17207)
    worst = 0.
    for i in range(250):
        family = "entropy" if i % 2 == 0 else "harmonic"
        par, d, tau = rng.uniform(.2, 3.), rng.uniform(.35, .98), rng.uniform(.15, .8)
        responses = observations(family, par, d, tau)
        assert np.max(np.abs(np.array(literal(family, par, d, tau, P))-responses)) < 1.e-13
        recovered = recover(family, responses)
        worst = max(worst, max(abs(x-y) for x, y in zip((par,d,tau), recovered.values())))
        e = recover("entropy", responses)
        h = recover("harmonic", responses)
        g, a = e["parameter"], h["parameter"]
        record = contrast(g, a)
        for p in (.15, .35, .65, .85):
            delta = entropy(g, p) - harmonic(a, p)
            assert (P-p)*delta > 0.
        sweep = np.linspace(.001, .999, 401)
        test = np.max(np.abs(-np.log1p(sweep*expm1(-g*D))/g - harmonic(a, sweep)))
        assert test <= record["gap"] + 1.e-13
    assert worst < 1.e-10
    return dict(count=250, max_error=worst)


if __name__ == "__main__":
    result = dict(example=benchmark(), check=checks())
    Path(__file__).with_suffix(".json").write_text(json.dumps(result, indent=2) + "\n")
    print(result)
