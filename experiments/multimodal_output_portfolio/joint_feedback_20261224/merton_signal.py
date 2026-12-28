"""Two-date four-head allocation in a Brownian model with a common preference signal."""
import math
import numpy as np
from scipy.optimize import minimize, brentq
from scipy.special import ndtr, roots_hermitenorm
from resource_opt import require

RATES = (.4, 2.)
Y = .65
NOISE = .5
D = math.hypot(1., NOISE)
FIRST = np.array([.20, .16, .15, .13])
SECOND = np.array([.22, .17, .12, .18])
K, J = .30, .34
S = np.array([.21, .08, -.05, -.23])
R = np.array([.26, .08, -.08, -.17])
SIGMA = np.array([.18, .25, .23, .30])
COV = np.outer(R, R)+np.diag(SIGMA**2)
EQUAL = np.full(4, .25)


def density(x):
    return np.exp(-.5*x*x)/math.sqrt(2.*math.pi)


def score(z):
    return brentq(lambda c: sum(.5*math.exp(-a*c)/a for a in RATES)-z, -10., 60., xtol=1.e-14)


def project(x):
    v = -np.sort(-x, axis=-1)
    levels = (np.cumsum(v, axis=-1)-1.)/np.arange(1, 5)
    return np.maximum(x-levels.max(axis=-1, keepdims=True), 0.)


def check(a):
    require(abs(a.sum(-1)-1.).max() < 1.e-10 and a.min() >= -1.e-14 and a.shape[-1] == 4, "capacity")


def payoff(x, u, b):
    return (Y+FIRST @ u-.5*K*(u @ u)+x*(S @ u)+b @ SECOND-.5*J*(b*b).sum(-1))


def condition(x, signal, u, b, corr=1.):
    """Integrate the future shared Gaussian and all four independent shocks conditional on date one."""
    noise = b @ COV
    var = (noise*b).sum(-1)
    y = payoff(x, u, b)
    due = np.zeros(len(x))
    du = np.zeros_like(b)
    db = np.zeros_like(b)
    for e, rate in zip((-1., 1.), RATES):
        d = e*(signal-corr*rate*(b @ R))/D
        q = np.exp(-rate*y+.5*rate**2*var)
        loss = q*ndtr(d)
        due += loss/rate
        du -= loss[:, None]*(FIRST-K*u+x[:, None]*S)
        db += loss[:, None]*(J*b-SECOND+rate*noise)-(e*corr/D*q*density(d))[:, None]*R
    return due, du, db


def second(x, signal, u, corr=1.):
    """Vectorized projected acceleration on log loss. Check the result by the simplex support gap."""
    old = np.tile(EQUAL, (len(x), 1))
    y = old
    for i in range(240):
        v, _, g = condition(x, signal, u, y, corr)
        b = project(y-.5*g/v[:, None])
        if i % 12 == 11 and abs(b-old).max() < 1.e-11:
            break
        y = b+(.55 if i > 0 else 0.)*(b-old)
        old = b
    v, gu, gb = condition(x, signal, u, b, corr)
    gap = ((gb*b).sum(1)-gb.min(1))/v
    check(b)
    require(abs(gap).max() < 1.e-8, "conditional gap")
    return b, v, gu, gb, float(gap.max())


def quadrature(n, corr):
    x, w = roots_hermitenorm(n)
    w /= math.sqrt(2.*math.pi)
    if corr == 1.:
        return x, x, w
    require(corr == 0., "signal law")
    return np.repeat(x, n), np.tile(x, n), np.outer(w, w).ravel()


def fit(n, kind):
    corr = float(kind != "independent")
    x, signal, w = quadrature(n, corr)
    static = kind == "commit"
    require(kind in ("independent", "dynamic", "commit"), "strategy")

    def objective(a):
        u = a[:4]
        if static:
            b = np.tile(a[4:], (len(x), 1))
            v, gu, gb = condition(x, signal, u, b, corr)
            return float(w @ v), w @ np.column_stack((gu, gb))
        _, v, gu, _, _ = second(x, signal, u, corr)
        return float(w @ v), w @ gu

    init = np.tile(EQUAL, 1+int(static))
    rows = np.kron(np.eye(1+int(static)), np.ones((1, 4)))
    result = minimize(objective, init, jac=True, method="SLSQP", options=dict(ftol=1.e-14, maxiter=100),
                      constraints=dict(type="eq", fun=lambda a: rows @ a-1., jac=lambda a: rows),
                      bounds=[(0., 1.)]*len(init))
    require(result.success, "first allocation")
    u = project(result.x.reshape(-1, 4))
    check(u)
    v, g = objective(u.ravel())
    gap = g @ u.ravel()-g.reshape(-1, 4).min(1).sum()
    require(abs(gap) < 5.e-7, "first-order gap")
    return dict(order=n, first=u[0].tolist(), last=u[1].tolist() if static else None, loss=v, ce=score(v),
                gap=float(gap), steps=int(result.nit))


def local(y=Y, x=0., t=2.):
    """Instantaneous allocation for an infinitesimal final interval at a fixed (t,x,y)."""
    low, high = RATES
    dev = math.sqrt(2.-t+NOISE**2)
    p = ndtr(x/dev)
    l, h = math.exp(-low*y), math.exp(-high*y)
    a = ((1.-p)*l*low+p*h*high)/((1.-p)*l+p*h)
    c = density(x/dev)/dev*(h-l)/((1.-p)*l+p*h)
    scale = J*np.eye(4)+a*COV
    plans = []
    for shift in [c, 0.]:
        b = EQUAL
        for i in range(100):
            b = project(b+SECOND+shift*R-scale @ b)
        g = SECOND+shift*R-scale @ b
        check(b)
        require(g.max()-g @ b < 1.e-12, "instantaneous gap")
        plans.append(dict(b=b.tolist(), value=float((SECOND+c*R) @ b-.5*b @ scale @ b)))
    return dict(risk=float(a), cross=float(c), plans=plans, gain=plans[0]["value"]-plans[1]["value"])


def committed(u, b):
    """Independent closed form integrating both dates, with the two allocations fixed before date one."""
    v = payoff(0., u, b)
    vol = (S @ u)**2+b @ COV @ b
    hedge = S @ u+R @ b
    dev = math.sqrt(2.+NOISE**2)
    loss = 0.
    gu, gb = np.zeros(4), np.zeros(4)
    for e, a in zip((-1., 1.), RATES):
        d = -e*a*hedge/dev
        q = math.exp(-a*v+.5*a*a*vol)
        l = q*ndtr(d)
        loss += l/a
        gu += l*(K*u-FIRST+a*S*(S @ u))-q*e*density(d)/dev*S
        gb += l*(J*b-SECOND+a*COV @ b)-q*e*density(d)/dev*R
    gap = gu @ u-gu.min()+gb @ b-gb.min()
    return dict(loss=float(loss), gap=float(gap), ce=[score(loss), score(loss-gap)])
