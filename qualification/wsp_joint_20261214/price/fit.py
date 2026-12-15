"""Physical proposals for two-layer PRICE. Direct edits use only forward probes and linear algebra."""
from __future__ import annotations

import numpy as np
from numpy.linalg import norm
from scipy.linalg import eigh
from scipy.special import expit, softmax, ndtr

from price import Pairs, gelu, require


def clip(v, r):
    return v * min(1., r / max(norm(v), 1e-200))


class Space:
    """Coordinates preserve the norms of the effective low-rank weights, not of their factors."""

    def __init__(self, a, support, scale):
        sel = (a.day < a.days[2]) & (a.y >= 0)
        self.y, self.day = a.y[sel], a.day[sel]
        self.pairs = Pairs(self.day, self.y)
        self.z = a.z0[sel]
        self.w = a.w + a.l - a.p
        x = a.Z[sel]
        d1, d3 = a.L - a.P, a.l - a.p
        self.q = np.linalg.qr(a.B1, mode="reduced")[0]
        if support == "joint16":
            # Seven class centroids and one state contrast, selected without labels.
            columns = np.vstack([x.mean(0), x[0].mean(0) - x[-1].mean(0)])
            self.v = np.linalg.qr(columns.T, mode="reduced")[0]
        elif support == "joint1536":
            self.v = np.eye(x.shape[-1])
        else:
            self.v = np.empty((x.shape[-1], 0))
        self.x = (x @ self.v).reshape(len(x) * 7, self.v.shape[1])
        self.s = (a.S[sel] + x @ d1.T).reshape(-1, 4)
        self.g0 = gelu(self.s)
        self.scale = scale
        h = a.Hcur[sel]
        if support == "row64":
            variation = h - h.mean(axis=1, keepdims=True)
            importance = np.sum((variation - variation.mean(0))**2, axis=(0, 1))
            self.mask = np.sort(np.argsort(-importance, kind="stable")[:64])
        else:
            self.mask = np.arange(768)
        self.h = h[:, :, self.mask].reshape(-1, len(self.mask))
        self.at = (self.q.T @ d1 @ self.v).ravel()
        self.bt = d3[self.mask].copy()
        self.fixed1 = d1 - self.lift(self.at)
        self.fixed3 = d3.copy()
        self.fixed3[self.mask] = 0.
        self.r1 = np.sqrt((a.r1 - 1.e-7)**2 - norm(self.fixed1)**2)
        self.r3 = np.sqrt((scale * a.r3 - 1.e-7)**2 - norm(self.fixed3)**2)
        require(norm(self.at) <= self.r1 and norm(self.bt) <= self.r3, "infeasible source")

    def lift(self, c):
        return self.q @ c.reshape(2, -1) @ self.v.T

    def expand(self, u, v):
        d3 = self.fixed3.copy()
        d3[self.mask] = v
        return self.fixed1 + self.lift(u), d3

    def forward(self, u, v):
        delta = v - self.bt
        z = self.z.ravel() + self.h @ delta
        s, gain, w4 = None, None, None
        if len(u):
            s = self.s + self.x @ ((u - self.at).reshape(2, -1).T @ self.q.T)
            gain = gelu(s) - self.g0
            w4 = self.w[:4] + delta[:4]
            z += gain @ w4
        return z.reshape(-1, 7), (s, gain, w4)

    def backprop(self, u, v, loss):
        z, (s, gain, w4) = self.forward(u, v)
        if loss == "ce":
            g = (softmax(z, axis=1) - np.eye(7)[self.y]) / len(z)
        else:
            h = self.pairs.margin(z)
            g = self.pairs.transpose(self.pairs.weights * (
                (h - 2.) / 4 if loss == "square" else -expit(-h)))
        g = g.ravel()
        dv = g @ self.h
        du = np.empty(0)
        if len(u):
            dv[:4] += g @ gain
            deriv = (s * np.exp(-.5*s*s) / np.sqrt(2*np.pi)
                     + ndtr(s))
            du = (self.q.T @ ((g[:, None] * deriv * w4).T @ self.x)).ravel()
        return du, dv

    def adam(self, loss, lr, steps=256):
        params = [self.at / self.r1, self.bt / self.r3]
        m = [np.zeros_like(w) for w in params]
        s = [np.zeros_like(w) for w in params]
        for t in range(1, steps+1):
            grads = self.backprop(params[0] * self.r1, params[1] * self.r3, loss)
            for i, r in enumerate((self.r1, self.r3)):
                d = grads[i] * r
                m[i] = .9 * m[i] + .1 * d
                s[i] = .999 * s[i] + .001 * d * d
                step = (m[i] / (1 - .9**t)) / (np.sqrt(s[i] / (1 - .999**t)) + 1e-8)
                params[i] = clip(params[i] - lr * step, 1.)
        return params[0] * self.r1, params[1] * self.r3

    def system(self, pairs):
        sqrtw = np.sqrt(pairs.weights)
        A = pairs.margin(self.h.reshape(len(self.y), 7, -1)) * sqrtw[:, None]
        C = np.empty((len(A), len(self.at)))
        # Exact row response. Only probe the nonlinear hidden subspace, never differentiate it.
        for k in range(len(self.at)):
            du = np.zeros_like(self.at)
            du[k] = .001
            plus, _ = self.forward(self.at + du, self.bt)
            minus, _ = self.forward(self.at - du, self.bt)
            C[:, k] = sqrtw * pairs.margin(plus - minus) / .002
        target = (2 - pairs.margin(self.z)) * sqrtw + A @ self.bt + C @ self.at
        return A, C, target

    def direct(self, labels=None):
        pairs = self.pairs if labels is None else Pairs(self.day, labels)
        A, C, target = self.system(pairs)
        row = Ball(A)
        u = self.at
        if len(u):
            hidden = Ball(C)
            for _ in range(8):
                v = row.solve(target - C @ u, self.r3)
                u = hidden.solve(target - A @ v, self.r1)
        return u, row.solve(target - C @ u, self.r3)

    def pgd(self, steps=256):
        A, _, target = self.system(self.pairs)
        g = A.T @ A
        rhs = A.T @ target
        # Safe upper bound on the gradient Lipschitz constant.
        L = norm(g)
        v = self.bt
        for _ in range(steps):
            v = clip(v - (g @ v - rhs) / L, self.r3)
        return self.at, v


class Ball:
    """Spectral trust-region least squares. No iterative neural training."""
    def __init__(self, a):
        self.a = a
        self.l, self.U = eigh(a.T @ a)
        self.l = self.l.clip(0.)

    def solve(self, target, radius):
        rhs = self.a.T @ target
        b = self.U.T @ rhs
        # Minimum-norm interior solution, with a pseudoinverse at numerical rank.
        keep = self.l > 1e-13 * self.l[-1]
        v = np.zeros_like(b)
        v[keep] = b[keep] / self.l[keep]
        lam = 0.
        if norm(v) > radius:
            lo, hi = 0., norm(b) / radius
            for _ in range(72):
                mid = (lo + hi) / 2
                if norm(b / (self.l + mid)) > radius:
                    lo = mid
                else:
                    hi = mid
            v = b / (self.l + hi)
            lam = hi
        u = self.U @ v
        residual = self.a.T @ (self.a @ u - target) + lam*u
        require(norm(u) <= radius * (1+1e-9) and norm(residual) < 1.e-7, "KKT residual")
        return u
