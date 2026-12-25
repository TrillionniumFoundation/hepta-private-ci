"""Ridge on full-distribution residuals vs backprop through a conditional mixture."""
import numpy as np
from ..data import require


def moments(f):
    m = f.x.T@(f.scale[:,None]*f.x)+np.eye(f.x.shape[1])
    r = f.x.T@f.target
    return m,r


def solution(m,r):
    w = np.linalg.solve(m,r)
    require(np.linalg.norm(m@w-r)<1e-7,"normal equations")
    return w


def iterative(m,r,steps=128):
    # Gradient iteration for half the ridge objective, L is the largest eigenvalue.
    step = 1/np.linalg.eigvalsh(m)[-1]
    w = np.zeros_like(r)
    for i in range(steps):
        w += step*(r-m@w)
    return w


def loss(f,u):
    p = f.base+u[f.group]*f.diff
    require(np.all(p>0) and np.all(np.isfinite(p)),"mixture")
    return -float(f.weight@np.log2(p))/int(f.weight.sum())


def brier(f,u):
    return float((f.offset+u*(u*f.scale-2*f.target)).sum()/f.weight.sum())


def mle(f):
    def grad(s):
        return -float(f.weight@(f.diff/(f.base+s*f.diff)))
    if grad(0)>=0:
        return 0.
    if grad(1)<=0:
        return 1.
    a,b = 0.,1.
    for i in range(56):
        c = (a+b)/2
        if grad(c)>0:
            b = c
        else:
            a = c
    return (a+b)/2


def init(width,hidden=12):
    rng = np.random.default_rng(24122698)
    return [rng.normal(size=(width,hidden))/np.sqrt(width),
            rng.normal(size=hidden)/np.sqrt(hidden),np.zeros(1)]


def forward(x,w):
    h = np.tanh(x@w[0])
    return h,1/(1+np.exp(-(h@w[1]+w[2])))


def gradients(f,w):
    h,u = forward(f.x,w)
    delta = -f.weight*f.diff/(f.base+f.diff*u[f.group])
    du = np.bincount(f.group,weights=delta,minlength=len(u))/f.weight.sum()
    da = du*u*(1-u)
    dh = (da[:,None]*w[1])*(1-h*h)
    return [f.x.T@dh,h.T@da,np.array([da.sum()])]


def hidden(f,steps=40):
    w = init(f.x.shape[1])
    m = [np.zeros_like(x) for x in w]
    v = [np.zeros_like(x) for x in w]
    for t in range(1,steps+1):
        for k,g in enumerate(gradients(f,w)):
            m[k] = .9*m[k]+.1*g
            v[k] = .999*v[k]+.001*g*g
            w[k] -= .03*(m[k]/(1-.9**t))/(np.sqrt(v[k]/(1-.999**t))+1e-8)
    return w
