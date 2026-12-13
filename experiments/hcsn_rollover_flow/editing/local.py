"""Closed and gradient solvers on exactly the same frozen real-valued rows."""
from __future__ import annotations

import numpy as np
from scipy.linalg import cho_factor, cho_solve, null_space
from scipy.optimize import minimize
from scipy.special import softmax, log_softmax


def ridge(z, y, penalty):
    if penalty <= 0:
        raise ValueError("positive penalty required")
    gram = z.T @ z
    gram.flat[::gram.shape[0]+1] += penalty
    return cho_solve(cho_factor(gram, lower=True), z.T @ y)


def rls(z, y, penalty):
    a = z.T @ z + penalty*np.eye(z.shape[1])
    f = cho_factor(a, lower=True)
    return cho_solve(f, z.T @ y), cho_solve(f, np.eye(len(a)))


def append(w, p, k, y):
    """Woodbury update for NEW rows. Never mutate w or p."""
    pk = p @ k.T
    g = cho_solve(cho_factor(np.eye(len(k))+k @ pk, lower=True), pk.T).T
    cov = p - g @ pk.T
    return w + g @ (y-k @ w), (cov+cov.T)*.5


def correct(w, p, k, old_target, new_target):
    """Only replace labels of k ALREADY fitted, leaving its design unchanged."""
    return w + p @ (k.T @ (new_target-old_target))


def null_edit(w, anchor, k, y):
    """Minimal norm constrained least squares edit. Exact if k @ N has full row rank."""
    n = null_space(anchor)
    if not n.shape[1]:
        return w.copy(), 0
    delta = n @ np.linalg.lstsq(k @ n, y-k @ w, rcond=1e-10)[0]
    return w + delta, int(n.shape[1])


def cg(z, y, penalty, steps):
    """Per-output conjugate gradients. Products use forward/residual-backward operations."""
    w = np.zeros((z.shape[1],y.shape[1]))
    r = z.T @ y
    d = r.copy()
    norm = np.einsum('ij,ij->j',r,r)
    for _ in range(steps):
        a = z.T @ (z @ d) + penalty*d
        alpha = norm / np.maximum(np.einsum('ij,ij->j',d,a),1.e-30)
        w += alpha*d
        r -= alpha*a
        newnorm = np.einsum('ij,ij->j',r,r)
        d = r + (newnorm / np.maximum(norm,1.e-30))*d
        norm = newnorm
    return w


def softmax_bp(z, y, penalty, steps=60):
    """Exact backpropagation through the linear head with L-BFGS line search."""
    def fg(a):
        w = a.reshape(z.shape[1], y.shape[1])
        logits = z @ w
        cost = -np.sum(y * log_softmax(logits, axis=1)) + .5*penalty*np.sum(w*w)
        grad = z.T @ (softmax(logits,axis=1)-y) + penalty*w
        return cost, grad.ravel()
    opt = minimize(fg, np.zeros(z.shape[1]*y.shape[1]), jac=True, method="L-BFGS-B",
                   options=dict(maxiter=steps, ftol=1.e-8))
    return opt.x.reshape(z.shape[1],y.shape[1])


def acc(scores, labels):
    return float(np.mean(scores.argmax(axis=1)==labels))


def gate(w, candidate, z, y, k, target, tolerance=.005):
    """Return a candidate only when the disjoint validation and edit gates pass."""
    if not np.all(np.isfinite(candidate)):
        return w, False
    new = z @ candidate
    edited = k @ candidate
    if not np.all(np.isfinite(new)) or not np.all(np.isfinite(edited)):
        return w, False
    if (acc(new, y) >= acc(z @ w,y)-tolerance and
            acc(edited, target) > acc(k @ w,target)):
        return candidate, True
    return w, False


def ridge_dual(z,y,penalty):
    """Identical ridge solution in sample coordinates, useful for wide feature maps."""
    if penalty<=0:
        raise ValueError("positive penalty required")
    kernel=z @ z.T
    kernel.flat[::len(kernel)+1] += penalty
    return z.T @ cho_solve(cho_factor(kernel, lower=True), y)
