"""Continuous boundary messages, two-state dual-contact cell, local inversion and BPTT."""
import numpy as np
from theory.contact import contact_channels, match

DT, EPS, CENTER = 0.45, 0.12, 0.10
BASE = match()
SCALE = 256
GRID = np.arange(-8*SCALE, 8*SCALE+1) / SCALE
A, R, AX, RX = contact_channels(BASE, GRID)
K, KX = 1 + 0.7*A/(1+A), 0.7*AX/(1+A)**2
# Cubic Hermite interpolation, with exact first derivatives at grid nodes.
def coeff(y, dy):
    a, d, b = y[:-1], np.diff(y), dy/SCALE
    return np.column_stack([a,b[:-1],3*d-2*b[:-1]-b[1:],b[:-1]+b[1:]-2*d])

LOOK = np.column_stack((coeff(K, KX), coeff(R, RX)))


def terms(s, mode, gain):
    x = s+CENTER
    if mode == 'leak':
        return 1., 0., 0., 0.
    if mode == 'poly':
        # C1 clipped cubic matching risk and its slope at the center.
        mid = 8*SCALE+round(SCALE*CENTER)
        t = np.clip(0.5 + s*(-RX[mid]/(3*R[mid])),0,1)
        k = 1 + .7*(x>0)*x*x/(.4+x*x)
        q = 2*R[mid]*(1-3*t*t+2*t**3)
        return k, gain*q, .56*np.maximum(0,x)/(.4+x*x)**2, gain*4*RX[mid]*t*(1-t)
    if not np.all(np.isfinite(x)) or np.max(abs(x))>=8:
        raise ArithmeticError('Table domain')
    z = (x+8)*SCALE
    idx = np.floor(z).astype(int)
    d = z-idx
    a,b,c,e,f,g,h,j = np.moveaxis(LOOK[idx],-1,0)
    k = a+d*(b+d*(c+d*e))
    kx = SCALE*(b+d*(2*c+3*d*e))
    r = gain*(f+d*(g+d*(h+d*j)))
    rx = gain*SCALE*(g+d*(2*h+3*d*j))
    if mode == 'no_call':
        k,kx = 1.,0.
    if mode == 'no_risk':
        r,rx = 0.,0.
    return k,r,kx,rx


def lag(x):
    return np.concatenate((x,np.pad(x[:,:-1],((0,0),(1,0),(0,0))),np.ones((*x.shape[:2],1))),2)


def flow(u, mode='hx', gain=1.5, tape=False):
    """Transmit log(B0/B)=s. V=B0 exp(CENTER), B=B0 exp(-s)."""
    s = np.zeros_like(u[:,0])
    h = terms(s,mode,gain)[1]
    out, cache = [], []
    for t in range(u.shape[1]):
        k,r,kx,rx = terms(s,mode,gain)
        if tape:
            cache.append((1-DT*(k+kx*s+rx), DT*EPS*rx))
        s,h = s+DT*(-k*s-r+h+u[:,t]), h+DT*EPS*(r-h)
        out.append(s)
    return np.stack(out,1),cache


def inverse(target,mode,gain):
    """Exact left inverse with a prescribed trajectory of log boundaries."""
    s = np.zeros_like(target[:,0])
    h = terms(s,mode,gain)[1]
    controls = []
    for nxt in np.moveaxis(target,1,0):
        k,r,_,_ = terms(s,mode,gain)
        controls.append((nxt-s)/DT + k*s+r-h)
        s,h = nxt,h+DT*EPS*(r-h)
    return np.stack(controls,1)


def vjp(grad, cache):
    adj_s,adj_h = 0.,0.
    out = []
    for t in reversed(range(len(cache))):
        adj_s = adj_s + grad[:,t]
        out.append(DT*adj_s)
        a,b = cache[t]
        adj_s,adj_h = a*adj_s+b*adj_h,DT*adj_s+(1-DT*EPS)*adj_h
    return np.stack(out[::-1],1)


def ridge(x,y,lam):
    x,y = x.reshape(-1,x.shape[-1]),y.reshape(-1,y.shape[-1])
    l = lam*np.eye(x.shape[1])
    l[-1,-1] = 0
    return np.linalg.solve(x.T@x+len(x)*l,x.T@y)


def readout(x,pool):
    if pool=='flat':
        return np.c_[x.reshape(len(x),-1),np.ones(len(x))]
    return np.c_[x.mean(1),np.sqrt(1.e-6+x.var(1)),x[:,-1],np.ones(len(x))]


def forward(X,weights,mode,gain,pool):
    cache = []
    x = X
    for w in weights[:-1]:
        a = lag(x)
        x,tape = flow(a@w,mode,gain,True)
        cache.append((a,tape,x))
    z = readout(x,pool)
    return z@weights[-1],(cache,z)


def backward(weights,cache,error,pool):
    stages,z = cache
    grads = [z.T@error]
    delta = error@weights[-1][:-1].T
    x = stages[-1][2]
    if pool=='flat':
        grad = delta.reshape(x.shape)
    else:
        mean,sd,last = np.split(delta,3,1)
        grad = (mean[:,None]+sd[:,None]*(x-x.mean(1,keepdims=True))/np.sqrt(1.e-6+x.var(1,keepdims=True)))/x.shape[1]
        grad[:,-1] += last
    for (a,tape,_),w in zip(stages[::-1],weights[-2::-1]):
        du = vjp(grad,tape)
        grads.append(a.reshape(-1,a.shape[-1]).T@du.reshape(-1,du.shape[-1]))
        grad,delay = np.split(du@w[:-1].T,2,2)
        grad[:,:-1] += delay[:,1:]
    return grads[::-1],grad


def write(X,Y,mode,gain,pool,seed,width=24,depth=2,lam=.001,amplitude=.22):
    """Fit *every* affine layer without gradients or a trained teacher."""
    x = X
    rng = np.random.default_rng(seed)
    weights = []
    for layer in range(depth):
        a = lag(x)
        # Whitened random directions in training coordinates, plus supervised
        # class projections fitted only to the current prefix feature.
        scaled = a[:,:,:-1]/np.maximum(a[:,:,:-1].std((0,1)),.01)
        v = scaled@rng.standard_normal((scaled.shape[2],width))
        v[:,:,:Y.shape[1]] = a@ridge(a,np.broadcast_to(Y[:,None,:],(*a.shape[:2],Y.shape[-1])),.003)
        v = (v-v.mean((0,1)))/np.maximum(v.std((0,1)),1.e-6)
        target = amplitude*np.tanh(v)
        for t in range(1,x.shape[1]):
            target[:,t] = .65*target[:,t]+.35*target[:,t-1]
        desired = inverse(target,mode,gain)
        w = ridge(a,desired,1.e-5)
        weights.append(w)
        x = flow(a@w,mode,gain)[0]
    weights.append(ridge(readout(x,pool),Y,lam))
    return weights
