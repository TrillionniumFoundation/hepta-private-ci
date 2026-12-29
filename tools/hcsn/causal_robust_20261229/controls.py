"""Retrospective, direct probability controls. No fitting of the HCSN trunk."""
import math
import numpy as np
from scipy.optimize import brentq
from scipy.special import softmax

K = np.array([.5, 2, 8, 32, 128, 512, 2048])
Q = 1 << 24
H = 7/12 * .75**np.arange(3) + 29/12 * .375**np.arange(3)
RHO = H[1]/H[0]
NLL_BOUND = 2*12.8*4.5/Q


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def mixture(prob, tol=1e-9):
    """Simplex log-likelihood. Exchange exact mass or solve interior moments.

    Accumulate probabilities of unique rows. The concavity gap certificate is
    still for the full uncompressed sample. No outer validation score as input.
    """
    p = np.asarray(prob, float)
    require(p.ndim == 2 and len(p) and p.shape[1] == len(K) and np.isfinite(p).all()
            and (p > 0).all() and (p <= 1).all(), 'likelihoods')
    scaled = np.ascontiguousarray(p/p.max(axis=1, keepdims=True))
    packed = scaled.view('V%d' % (scaled.dtype.itemsize*len(K))).ravel()
    _, rows, n = np.unique(packed, return_index=True, return_counts=True)
    p = scaled[rows]
    share = n/n.sum()
    alpha = np.ones(len(K))/len(K)
    for i in range(5001):
        den = p @ alpha
        derivatives = p.T @ (share/den)
        j = int(derivatives.argmax())
        gap = max(float(derivatives[j])-1, 0.)
        if gap <= tol:
            require(alpha.min() >= 0 and abs(alpha.sum()-1) < 1e-12, 'simplex')
            return dict(weights=alpha.tolist(), gap=gap, swaps=i, count=int(n.sum()))
        k = int(np.argmin(np.where(alpha > 0, derivatives, np.inf)))
        require(j != k, 'precision limit')
        delta = np.zeros_like(alpha)
        delta[j], delta[k] = 1., -1.
        # Interior moment equations E[(p_j-p_k)/(p @ alpha)]=0 on the
        # active face. Solve the linearization with mass constraint built in.
        active = np.flatnonzero(alpha>0)
        if alpha[j]>0 and len(active)>2:
            cols = active[active!=k]
            rel = (p[:,cols]-p[:,k,None])/den[:,None]
            gram = rel.T @ (share[:,None]*rel)
            rhs = derivatives[cols]-derivatives[k]
            w = np.linalg.lstsq(gram,rhs,rcond=1e-13)[0]
            if rhs @ w > 0:
                delta[cols],delta[k] = w,-w.sum()
        neg = np.flatnonzero(delta<0)
        border = -alpha[neg]/delta[neg]
        edge = int(neg[border.argmin()])
        bound = float(border.min())
        step = bound*delta
        direction = p @ step
        def slope(u):
            return np.dot(share,direction/(den+u*direction))
        u = 1. if slope(1.)>=0 else brentq(slope,0.,1.,xtol=1e-14)
        alpha = np.maximum(0.,alpha+u*step)
        if u==1.:
            alpha[edge] = 0.
        alpha /= alpha.sum()
    raise ValueError('mixture duality gap')


def fixed(p):
    return int(np.argmin(-np.log(p).mean(axis=0)))


def evidence(p, x, d):
    logp = np.log(p)
    z = np.zeros((d, len(K)))
    np.add.at(z, x, logp)
    active = np.unique(x)
    return z-z.mean(1, keepdims=True), active


class History:
    """Reconstruct from previous observations, including missing-key pauses."""
    def __init__(self, d):
        self.visits = np.zeros(d, dtype=int)
        self.buf = np.zeros((d, 3, len(K)))
        self.slow = np.full((d, len(K)), Q//2, dtype=np.int64)
        self.fast = self.slow.copy()
        self.bayes = np.zeros_like(self.fast, float)
        self.last = self.bayes.copy()

    @staticmethod
    def advance(b, a, z):
        drive = np.floor((5*Q//8)*(.5+.5*z)).astype(np.int64)
        return ((24*b+7*a+16)//32+Q//64, (3*a+4)//8+drive)

    @staticmethod
    def read(b, a):
        return 12.8*((b+3*a)/(4*Q)-.5)

    def update(self, p, x):
        e, ids = evidence(p, x, len(self.visits))
        require(np.max(self.visits[ids]) < 3, 'fourth query may not update')
        self.bayes += e
        self.visits[ids] += 1
        self.buf[ids, 1:] = self.buf[ids, :-1]
        z = np.tanh(e[ids]/4)
        self.buf[ids, 0] = z
        self.slow[ids], self.fast[ids] = self.advance(self.slow[ids], self.fast[ids], z)
        self.last[:] = 0.
        self.last[ids] = self.read(*self.advance(Q//2, Q//2, z))

    def scores(self):
        def kernel(coefficients):
            return np.einsum('dkj,k->dj', self.buf, coefficients)
        avg = kernel(np.ones(3))
        count = self.visits[:, None]
        scale = np.r_[0., np.cumsum(H)][count] / np.maximum(1, count)
        return dict(local=self.read(self.slow, self.fast), reset=np.zeros_like(self.bayes),
                    bayes=self.bayes.copy(), last=self.last.copy(), fir=kernel(H),
                    fast=kernel(3*.375**np.arange(3)), one_pole=kernel(3*RHO**np.arange(3)),
                    equal_lags=avg*scale, no_decay=3*avg, previous_visit=3*self.buf[:, 0].copy())


def effective(n, alpha):
    """One conditional pseudo-count for each key, with no query inputs."""
    denom = n[:, None]+K
    w = alpha/denom
    # Weighted harmonic mean of n + k, less n, in a stable form.
    return (w @ K)/w.sum(1)


def loss(p, alpha):
    return float(-np.log(np.sum(p*alpha, axis=1)).mean())


def pair(a, b):
    d = np.asarray(a) - np.asarray(b)
    w, l = int((d < -1e-10).sum()), int((d > 1e-10).sum())
    n = w+l
    p = min(1., 2*sum(math.comb(n, j) for j in range(min(w,l)+1))/2**n)
    omit = (d.sum()-d)/(len(d)-1)
    return dict(delta=float(d.mean()), wins=w, losses=l, p=p, omit=[float(omit.min()),float(omit.max())],
                max_abs=float(np.abs(d).max()), nominal=bool(len(d)>=12 and d.mean()<-.001
                                                            and p < .05 and omit.max()<0))
