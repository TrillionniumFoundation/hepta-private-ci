"""Last down-projection writes and exact derivatives for the same editable tensor."""
from dataclasses import dataclass
from hashlib import sha256
from itertools import product
import string

import numpy as np

from tiny_story import rms

ALPHABET = string.ascii_letters + string.digits + " ."
GRIDS = {"direct": list(product((0, 1), (.001, .03, 1., 30.))),
         "bp": list(product((0, 1), (.0003, .003), (8, 64)))}


def digest(d):
    return sha256(np.asarray(d, dtype="<f8").tobytes()).hexdigest()


@dataclass
class Batch:
    x: np.ndarray
    h: np.ndarray
    eps: np.ndarray
    y: np.ndarray

    @classmethod
    def raw(cls, key, h, y):
        scale = rms(h)
        return cls(key/scale, h/scale, 1.e-5/scale**2, np.array(y, dtype=int))

    def residual(self, delta):
        return self.h + self.x @ delta

    def logits(self, delta, u):
        r = self.residual(delta)
        return (r/np.sqrt(np.mean(r*r, 1, keepdims=True)+self.eps)) @ u.T

    def select(self, items):
        return Batch(self.x[items], self.h[items], self.eps[items], self.y[items])


class ActionEncoder:
    def __init__(self, m, t, domain, count):
        self.net = m
        self.domain = {"airline": "a", "retail": "r"}[domain]
        self.tok = t
        self.codes = np.array([t.id[c.encode()] for c in ALPHABET])
        self.labels = np.array([t.id[c.encode()] for c in string.ascii_uppercase[:count]])
        self.u = m.unembed[self.labels]
        self.cache = {}

    def prompt(self, x):
        a = np.asarray(x)
        if a.shape != (64,) or not np.isin(a, [0, 1]).all():
            raise ValueError("binary projection")
        return [1, self.tok.id[self.domain.encode()], *self.codes[np.flatnonzero(a)].tolist(),
                self.tok.id[b":"]]

    def batch(self, rows):
        for row in rows:
            if row.x not in self.cache:
                key, h = self.net.forward(self.prompt(row.x))
                self.cache[row.x] = key[-1].copy(), h[-1].copy()
        x, h = zip(*(self.cache[r.x] for r in rows))
        return Batch.raw(np.stack(x), np.stack(h), [r.y for r in rows])


def language(m, t, texts):
    parts = []
    for s in texts:
        ids = t.encode(s)
        x, h = m.forward(ids[:-1])
        parts.append((x[1:], h[1:], ids[2:]))
    return Batch.raw(*(np.concatenate(a) for a in zip(*parts)))


def logp(z):
    a = z-z.max(axis=1, keepdims=True)
    return a - np.log(np.exp(a).sum(axis=1, keepdims=True))


def movement(lang, u, delta):
    p = logp(lang.logits(np.zeros_like(delta), u))
    q = logp(lang.logits(delta, u))
    labels = np.arange(len(p)), lang.y
    return dict(tokens=len(p), changed=int(np.sum(p.argmax(1) != q.argmax(1))),
                kl=float((np.exp(p)*(p-q)).sum(1).mean()),
                nll0=float(-p[labels].mean()), nll_delta=float((p[labels]-q[labels]).mean()))


def targets(a, u):
    """Minimum-norm displacement per row to impose the full masked score contrasts."""
    c = u[:-1]-u[-1]
    y = 2.*np.eye(len(u))[a.y]
    difference = y[:, :-1]-y[:, -1:] - a.h @ c.T
    return np.linalg.solve(c @ c.T, difference.T).T @ c


def direct(a, u, z, p, reg):
    x = a.x
    n = len(x)
    v = targets(a, u)
    g = x.T @ x / n
    penalty = reg*np.trace(g)/len(g)
    if p:
        g += p*(z.T @ z)/len(z)
    return np.linalg.solve(g+penalty*np.eye(len(g)), x.T @ v/n)


def outer(a, u):
    return a.x.T @ (targets(a, u)/np.sum(a.x**2, 1, keepdims=True))


def backward(a, u, z, d, p):
    r = a.residual(d)
    inv = (np.mean(r*r, 1, keepdims=True)+a.eps)**-.5
    unit = r*inv
    out = logp(unit @ u.T)
    take = np.arange(len(r)), a.y
    loss = -out[take].mean()
    dl = np.exp(out)
    dl[take] -= 1
    du = dl @ u / len(r)
    dr = inv*(du-unit*np.mean(du*unit, axis=1, keepdims=True))
    grad = a.x.T @ dr
    if p:
        dz = z @ d
        loss += p*np.sum(dz*dz)/len(z)
        grad += (2*p/len(z))*(z.T @ dz)
    return loss, grad


def bp(a, u, z, p, lr, steps):
    d = np.zeros((a.x.shape[1], a.h.shape[1]))
    m, v = np.zeros_like(d), np.zeros_like(d)
    for step in range(1, steps+1):
        _, g = backward(a, u, z, d, p)
        m = .9*m+.1*g
        v = .999*v+.001*g*g
        d -= lr*(m/(1-.9**step))/(np.sqrt(v/(1-.999**step))+1.e-8)
    return d


def fit(method, i, a, u, z):
    return {"direct": direct, "bp": bp}[method](a, u, z, *GRIDS[method][i])
