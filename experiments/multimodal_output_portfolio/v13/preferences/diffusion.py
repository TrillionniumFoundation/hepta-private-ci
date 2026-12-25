"""Dynamic bounded preference, four correlated portfolios, fixed physical dynamics."""
import json
import numpy as np
from conditional import conditional

K = np.array([1, -1, 2, -2])
C = K/np.sqrt(10.)
BETA = .08*np.array([1., 1., -1., -1.])
HALF = .5*float(BETA @ BETA)
EPS = .5
AMPLITUDE = .1
BASE = .25
T = np.pi**2/10
NOISE = 2*np.concatenate((np.eye(4), -np.eye(4)))
LAW = np.full(8,1/8)


def reference(tau, x):
    damp = np.exp(-.5*tau)
    wave = AMPLITUDE*damp
    response = 2*HALF*EPS*(1.-damp)
    value = (BASE+HALF)*tau+wave*np.sin(x)+response*np.cos(x)
    slope = wave*np.cos(x)-response*np.sin(x)
    action = .25+(1.+EPS*np.cos(x))[:,None]*BETA - slope[:,None]*C
    return value, action


def project(a):
    """Euclidean projection on the four-head simplex."""
    s = -np.sort(-a,axis=1)
    shifts = (s.cumsum(1)-1.)/np.arange(1,5)
    idx = (s>shifts).sum(1)-1
    return np.maximum(a-shifts[np.arange(len(a)),idx,None],0.)


def solve(l):
    # n=l^2 and T=pi^2/10 make all branches hit grid points exactly.
    n, width = l*l, 10*l
    x = np.arange(width)*(2*np.pi/width)
    h = T/n
    scale = np.sqrt(h)
    gamma = 1./(1.+EPS*np.cos(x))
    mu = (BASE+gamma/8.)[:,None] + BETA
    idx = (np.arange(width)[:,None] + np.r_[K,-K])%width
    v = naive = AMPLITUDE*np.sin(x)
    max_drift = max_action = max_value = max_gap = 0.
    min_mass = 1.
    for k in range(1,n+1):
        ref, a_ref = reference(k*h,x)
        nxt = v[idx]
        cross = (nxt @ NOISE)/(8*scale)
        a = project(mu/gamma[:,None] - cross)
        returns = nxt + h*(mu*a).sum(-1,keepdims=True) + scale*(a @ NOISE.T)
        res = conditional(returns,LAW,gamma)
        v = res.value
        # Concavity bounds every competing portfolio by the supporting plane.
        gradient = h*mu + scale*(res.weight @ NOISE)
        gap = gradient.max(-1)-(gradient*a).sum(-1)
        min_mass = min(min_mass, float(res.weight.min()))
        max_gap = max(max_gap, float(gap.max()))
        max_drift += float(gap.max())
        max_action = max(max_action, float(abs(a-a_ref).max()))
        max_value = max(max_value, float(abs(v-ref).max()))
        # Ablate direct modulation of head exposure. Keep the exact hedging term.
        b = a_ref - EPS*np.cos(x)[:,None]*BETA
        returns = naive[idx]+h*(mu*b).sum(-1,keepdims=True)+scale*(b @ NOISE.T)
        naive = conditional(returns,LAW,gamma).value
    assert min_mass > 0. and max_gap<1.e-12
    assert min(v-naive) >= -1.e-10
    return dict(steps=n, width=width, value=float(v[0]), exact=float(ref[0]),
                unmodulated=float(naive[0]), gain=float(v[0]-naive[0]), min_weight=min_mass,
                max_dual_gap=max_gap, accumulated_gap=max_drift,
                max_action=max_action, max_value=max_value)


if __name__=="__main__":
    rows = [solve(l) for l in (5,10,20,40)]
    for coarse, fine in zip(rows,rows[1:]):
        for k in ("max_action","max_value"):
            assert 3.6 < coarse[k]/fine[k] < 4.4
    print(json.dumps(rows,indent=2,allow_nan=False))
