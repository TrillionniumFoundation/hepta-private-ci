"""Two-layer direct coordinate edits and true reverse-mode gradient baselines."""
import numpy as np
from scipy.optimize import minimize

from student import Adam
from teachers import require

RIDGE = 4.
WIDTH = 16


def start(dim, classes, width=WIDTH):
    u = np.random.default_rng(175).normal(size=(dim, width))/np.sqrt(8)
    return u, np.zeros((width+1, classes))


def features(x, u):
    return np.column_stack((np.maximum(0., x@u), np.ones(len(x))))


def scores(x, net):
    return features(x, net[0])@net[1]


def loss(x, y, net, prior):
    err = scores(x, net)-y
    return float(np.square(err).sum()+RIDGE*sum(np.square(a-b).sum()
                                              for a, b in zip(net, prior, strict=True)))


def readout(x, y, u, v0, save=None):
    """Optimal readout, optionally requiring zero change on save under this U."""
    h = features(x, u)
    basis = np.eye(h.shape[1])
    if save is not None:
        anchor = features(save, u)
        _, s, vt = np.linalg.svd(anchor, full_matrices=len(anchor) < h.shape[1])
        rank = int(np.sum(s > s[0]*np.finfo(float).eps*max(anchor.shape)))
        basis = vt[rank:].T
    z = h@basis
    dim = z.shape[1]
    sol = np.linalg.solve(z.T@z+RIDGE*np.eye(dim), z.T@(y-h@v0))
    v = v0+basis@sol
    if save is not None:
        require(np.max(abs(anchor@(v-v0))) < 1e-9, "preservation")
    return (u.copy(), v), dim


def scalar(roots, projection, norm2, baseline):
    """Minimize ridge plus ||r_i+v*max(0,t-root_i)||^2, dropping constants."""
    if not len(roots) or norm2 == 0:
        return baseline
    indices = np.argsort(roots, kind="stable")
    a, b = roots[indices], projection[indices]
    aa = RIDGE + norm2*np.arange(len(a)+1)
    bb = np.concatenate(([0.], np.cumsum(norm2*a-b)))+RIDGE*baseline
    cc = np.concatenate(([0.], np.cumsum(a*(norm2*a-2*b))))
    t = bb/aa
    t[:-1] = np.minimum(t[:-1], a)
    t[1:] = np.maximum(t[1:], a)
    values = t*(aa*t-2*bb)+cc
    return float(t[values.argmin()])


def sweep(x, y, net, prior):
    require(np.isin(x, (0., 1.)).all(), "binary inputs required")
    u, v = net[0].copy(), net[1]
    rows = [np.flatnonzero(col) for col in x.T]
    residual = scores(x, net)-y
    for k, vk in enumerate(v[:-1]):
        z = x@u[:, k]
        residual -= np.maximum(0., z)[:, None]*vk
        projection = residual@vk
        norm2 = vk@vk
        for j, idx in enumerate(rows):
            prev = u[j, k]
            target = scalar(prev-z[idx], projection[idx], norm2, prior[0][j, k])
            z[idx] += target-prev
            u[j, k] = target
        residual += np.maximum(0., z)[:, None]*vk
    require(np.max(abs(residual-(scores(x, (u, v))-y))) < 1e-9, "residual drift")
    fitted, _ = readout(x, y, u, prior[1])
    previous = loss(x, y, net, prior)
    require(loss(x, y, fitted, prior) <= previous+1e-9*(1+previous), "objective increased")
    return fitted


def edit(x, y, prior, times):
    net = readout(x, y, *prior)[0]
    for _ in range(times):
        net = sweep(x, y, net, prior)
    return net


def reverse(x, y, net, prior):
    u, v = net
    h = features(x, u)
    err = h@v-y
    du, dv = u-prior[0], v-prior[1]
    val = (np.square(err).sum()+RIDGE*(np.square(du).sum()+np.square(dv).sum()))/2
    gu = x.T@((err@v[:-1].T)*(h[:, :-1] > 0))+RIDGE*du
    gv = h.T@err+RIDGE*dv
    return float(val), (gu, gv)


def adam(x, y, prior, steps):
    net = readout(x, y, *prior)[0]
    opt = Adam(net)
    for _ in range(steps):
        opt.update(reverse(x, y, net, prior)[1])
    return net


def vector(net):
    return np.concatenate([w.ravel() for w in net])


def lbfgs(x, y, prior, steps=96):
    net = readout(x, y, *prior)[0]
    a, b = prior
    def unpack(w):
        return w[:a.size].reshape(a.shape), w[a.size:].reshape(b.shape)
    def objective(w):
        value, grad = reverse(x, y, unpack(w), prior)
        return value, vector(grad)
    out = minimize(objective, vector(net), method="L-BFGS-B", jac=True, options={"maxiter": steps})
    return unpack(out.x), dict(reason=str(out.message), steps=int(out.nit), evaluations=int(out.nfev))
