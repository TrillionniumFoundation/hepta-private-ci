"""在历史回答概率未知时，以同时置信集合选择保守的第四项偏好实验。"""
from math import ceil, log, sqrt, tanh
from pathlib import Path
import json
import numpy as np
from inverse import DGOOD as D, invert, sigmoid, logit
from timing import P, observations, recover, entropy, harmonic
from information import linear_system

ALPHA_FIT = .025
ALPHA_DECIDE = .025


def interval(count, n):
    """Bernoulli KL 区间，三组的六个单侧错误事件共享误差预算。"""
    if not 0 < count < n:
        raise ValueError("boundary counts require an unbounded logit endpoint")
    x = count / n
    def endpoint(other):
        a, b = x, other
        for _ in range(60):
            p = (a+b)/2.
            dev = x*log(x/p)+(1.-x)*log((1.-x)/(1.-p))
            if n*dev > log(6./ALPHA_FIT):
                b = p
            else:
                a = p
        return logit(b)
    return endpoint(0.), endpoint(1.)


def ask(rng, probs, sizes):
    counts = [int(rng.binomial(n, p)) for n, p in zip(sizes, probs, strict=True)]
    intervals = [interval(c, n) for c, n in zip(counts, sizes)]
    return dict(sizes=sizes, counts=counts, logits=intervals)


def shape(y):
    if not 0. < y < D*P:
        raise ValueError("payoff outside identifiable range")
    return invert(lambda gamma: entropy(gamma, P), y), y*(1.-P)*D/(D*P-y)


def stop(margin):
    if margin <= 0.:
        raise ValueError("no uniform separation")
    h = ceil(log((1.-ALPHA_DECIDE)/ALPHA_DECIDE) / margin)
    error = sigmoid(-h*margin)
    mean = h*tanh(h*margin/2.)/tanh(margin/2.)
    e, m = linear_system(h, sigmoid(margin))
    assert abs(e-error) < 1.e-8 and abs(m-mean) < 1.e-7*mean
    assert error <= ALPHA_DECIDE
    return dict(margin=margin, h=h, conditional_error=error, conditional_expected=mean)


def original(history):
    """历史为确定交付、晚揭示和早揭示。当前补偿能否在整个参数集上分离？"""
    (x, y), (a, b), (c, d) = history["logits"]
    low_e, high_h = 1., 0.
    assert 0. < x <= y and a > 0. and c > 0.
    # 对公用的确定性问题切小区间，保持每个区间内的向外包含关系。
    cuts = np.linspace(x, y, 257)
    for l, u in zip(cuts[:-1], cuts[1:]):
        late_lo, late_hi = D*a/u, D*b/l
        early_lo, early_hi = D*c/u, D*d/l
        if late_lo > early_hi:
            continue
        if early_hi >= D*P:
            return dict(separated=False)
        dE = shape(early_hi)[0]/shape(late_lo)[0]
        dH = 1./(1.+shape(early_lo)[1]-shape(late_hi)[1]) if early_lo > late_hi else 1.
        low_e = min(low_e, dE)
        high_h = max(high_h, dH)
    assert low_e < 1. and high_h > 0.
    out = dict(entropy_d_low=float(low_e), harmonic_d_high=float(high_h),
               separated=bool(low_e > high_h))
    if low_e > high_h:
        a, b = D*low_e**2, D*high_h**2
        out.update(credit=2*a*b/(a+b), test=stop(x*(a-b)/(a+b)))
    return out


def shifted(history, floor):
    """历史采用中心化终端确定对照，主动试验同时平移两项终端效用。"""
    (x, y), (a, b), (c, d) = history["logits"]
    assert x > 0. and c > 0.
    s = x/D, y/D
    tau = .2/d, .2/c
    d_range = sqrt(s[0]*tau[0]), min(1., sqrt(s[1]*tau[1]))
    offset = 3*D/8
    values = [offset + l/r for l in (a, b) for r in s]
    l, u = min(values), max(values)
    g_upper, level_lower = shape(l)
    g_lower, level_upper = shape(u)
    shifted_min = harmonic(level_lower + floor, P)
    out = dict(y=(l, u), gamma=(g_lower, g_upper), level=(level_lower, level_upper),
               discount=d_range, tau=tau, floor=floor, harmonic_shifted_low=shifted_min,
               separated=bool(shifted_min > u))
    if shifted_min > u:
        out.update(sure=.5*(shifted_min+u), test=stop(.5*s[0]*(shifted_min-u)))
    return out


def trial(rng, log_odds, rule):
    p = sigmoid(log_odds)
    s = n = 0
    while abs(s) < rule["h"]:
        n += 1
        s += 1 if rng.random() < p else -1
        if n > 5_000_000:
            raise ArithmeticError("safety limit")
    return dict(count=n, chose_harmonic=bool(s > 0), logit=log_odds)


def check_margins():
    # 用已知总体概率置入小置信盒，逐一核对可宣布分离时的最坏方向。
    rng = np.random.default_rng(10431)
    counts = [0, 0]
    for j in range(60):
        kind = "entropy" if j % 2 == 0 else "harmonic"
        par, d, tau = rng.uniform(.5, 2.), rng.uniform(.38, .76), rng.uniform(.14, .25)
        s = d*d/tau
        shared = observations(kind, par, d, tau)
        logs = list(map(logit, shared))
        make = lambda seq: dict(logits=[(l-.002, l+.002) for l in seq])
        band = shifted(make([logs[0], logs[1]-3*s*D/8, .2/tau]), 3*D)
        if band["separated"]:
            counts[0] += 1
            x = entropy(par,P) if kind == "entropy" else harmonic(par+3*D,P)
            sign = -1. if kind == "entropy" else 1.
            assert sign*s*(x-band["sure"]) >= band["test"]["margin"]
            assert band["discount"][0] <= d <= band["discount"][1]
        if j < 8:
            band = original(make(logs))
            if band["separated"]:
                counts[1] += 1
                sign = 1. if kind == "entropy" else -1.
                assert sign*(logs[0]-band["credit"]/tau) >= band["test"]["margin"]
    assert min(counts) > 0
    return counts


def experiment():
    seed = 23082
    rng = np.random.default_rng(seed)
    common = observations("entropy", 1., .58, .2)
    old = []
    for n in (50000, 1000000):
        hist = ask(rng, common, [n]*3)
        old.append(dict(history=hist, robust=original(hist)))
    shifted_trials = []
    for family in ("entropy", "harmonic"):
        truth = recover(family, common)
        d, tau, par = truth["discount"], truth["tau"], truth["parameter"]
        s = d*d/tau
        p = [common[0], sigmoid(logit(common[1])-s*3*D/8), sigmoid(.2/tau)]
        hist = ask(rng, p, [4096, 16384, 4096])
        results = [shifted(hist, x*D) for x in (1., 3.)]
        for state in results:
            if not state["separated"]:
                continue
            r = entropy(par, P) if family == "entropy" else harmonic(par+state["floor"], P)
            ell = s*(r-state["sure"])
            assert (ell if family == "harmonic" else -ell) >= state["test"]["margin"]
            state.update(realized=trial(rng, ell, state["test"]))
        shifted_trials.append(dict(truth=family, history=hist, experiments=results))
    return dict(seed=seed, fit=ALPHA_FIT, decide=ALPHA_DECIDE, original=old,
                shifted=shifted_trials, checked=check_margins())


if __name__ == "__main__":
    result = experiment()
    Path(__file__).with_suffix(".json").write_text(
        json.dumps(result, allow_nan=False, indent=2) + "\n")
    print(result)
