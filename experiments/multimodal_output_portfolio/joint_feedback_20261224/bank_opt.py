"""Allocate actual production jointly across dates, heads and a causal offer bank."""
from itertools import product
import math

import numpy as np
from scipy.optimize import linprog, minimize

from av_data import CUTS
from dates_opt import Allocation, FEES, future
from resource_opt import C, require


SETS = ("R", "L", "H", "RL", "RH", "RLH")


def tasks():
    for subset, risk, mode, group in product(("ordinary", "script"), ("fixed", "forward"),
                                              ("single", "feedback"), SETS):
        yield "_".join((subset, risk, mode, group)), (subset, risk, mode, group)


def design(prior, target, offers, scale):
    n, dates, k, d = offers.shape
    require((dates, d) == (4, 171) and prior.shape == target.shape == (n, d), "vectors")
    a = offers.reshape(n, 4*k, d)-prior[:, None]
    b = np.concatenate([a, (prior-target)[:, None]], axis=1)
    blocks = []
    for j, (l, r) in enumerate(zip(CUTS, CUTS[1:])):
        v = b[..., l:r]
        blocks.append((v @ v.transpose(0, 2, 1))/(2 if not j else r-l)/scale[j])
    return np.stack(blocks, 1)


def deliver(prior, target, offers, a, scale):
    """Independent vector calculation with all offers purchased at the same date."""
    out = prior.copy()
    losses, path = [], []
    for t in range(4):
        row = []
        for m, (l, r) in enumerate(zip(CUTS, CUTS[1:])):
            z = offers[:, t, :, l:r]-prior[:, None, l:r]
            out[:, l:r] += np.einsum("ik,ikj->ij", a[:, t, m], z)
            row.append(((out[:, l:r]-target[:, l:r])**2).sum(1)/(r-l if m else 2.))
        losses.append(np.stack(row, 1))
        path.append(out.copy())
    path = np.stack(path, 1)
    require(a.min() >= -1.e-12 and a.sum((1, 3)).max() <= 1.+1.e-10
            and path.min() >= -1.e-11 and path.max() <= 1.+1.e-11 and
            abs(path[:, :, :27].sum(2)-1.).max() < 1.e-10, "vectors")
    loss = np.stack(losses, 1)
    q = 1.-loss/scale
    cost = np.cumsum(a.sum(3) @ C, 1)
    require(cost.max() <= 15.+1.e-10, "cost")
    y = q.sum(2)/8.+q.min(2)/2.-(FEES+cost/16.)/256.
    return y, loss, cost, path


class Bank(Allocation):
    def __init__(self, data, subset, risk, mode, group, gram):
        super().__init__(data, subset, risk, "dist", mode)
        self.group = group
        k = self.k = len(group)
        self.compact = self.A
        self.limit = self.upper
        self.A = np.repeat(self.compact, k, axis=1)
        self.upper = np.repeat(self.limit, k)
        self.free = self.upper > 0.
        self.d *= k
        self.index = (self.index[:, None]*k+np.arange(k)).ravel()
        require(gram.shape == (self.n, 4, 4*k+1, 4*k+1)
                and np.isfinite(gram).all() and np.linalg.eigvalsh(gram).min() >= -1.e-9,
                "offer Gram")
        times = np.repeat(np.arange(4), k)
        mask = .5+.5*np.sign(times[:, None]-times[None])
        self.low = gram[:, :, :-1, :-1]*mask
        self.cross = gram[:, :, :-1, -1]
        self.prior = gram[:, :, -1, -1]

    def increments(self, x):
        return x.reshape(-1, 4, self.k)[self.nodes]

    def quality(self, x):
        a = self.increments(x)
        z = a.transpose(0, 2, 1, 3).reshape(self.n, 4, -1)
        prev = self.cross+np.einsum("nmij,nmj->nmi", self.low, z)
        change = (2*z*prev).reshape(self.n, 4, 4, self.k).sum(3)
        q = 1.-self.prior[:, :, None]-change.cumsum(2)
        spend = (a.sum(3) @ C).cumsum(1)
        return q.transpose(0, 2, 1), (z, prev), spend

    def gradient(self, w, g, alpha):
        z, prev = g
        u = future((w[:, None]*(.125+.5*alpha)).reshape(self.n, 4, 4)).transpose(0, 2, 1)
        u = np.repeat(u, self.k, 2)
        v = -2.*(u*prev+np.einsum("nmij,nmi->nmj", self.low, u*z))
        due = future(w.reshape(self.n, 4))[:, :, None]*C[None, None, :]/4096.
        marginal = v.reshape(self.n, 4, 4, self.k).transpose(0, 2, 1, 3)-due[:, :, :, None]
        return np.bincount(self.index, marginal.ravel(), minlength=self.d)

    def price(self, c):
        """The linear support only needs one best offer per head, history and date."""
        price = c.reshape(-1, self.k).max(1).clip(0.)
        lp = linprog(-price, A_ub=self.compact, b_ub=self.B,
                     bounds=list(zip(np.zeros_like(price), self.limit)), method="highs",
                     options=dict(primal_feasibility_tolerance=1.e-10,
                                  dual_feasibility_tolerance=1.e-10))
        require(lp.success, "prices")
        dual = np.maximum(0., -lp.ineqlin.marginals)
        cover = dual @ self.B+(price-self.compact.T @ dual).clip(0.) @ self.limit
        return float(cover), float(cover+lp.fun)

    def bound(self, x, tau):
        v, w, q, g, _, *_ = self.value(x)
        gap = q-q.min(1, keepdims=True)
        alpha = np.exp(-gap/tau)
        alpha /= alpha.sum(1, keepdims=True)
        correction = .5*(w @ (alpha*gap).sum(1))
        c = self.gradient(w, g, alpha)
        support, residual = self.price(c)
        disp = float(support-c @ x)
        require(correction >= -1.e-12 and disp >= -1.e-10 and abs(residual) < 1.e-8
                and correction <= .5*tau*math.log(4.)+1.e-12, "bound")
        return dict(value=float(v), correction=float(correction), linear=max(0., disp),
                    gap=float(correction+max(0., disp)), tau=tau, lp_error=residual)

    def fit(self):
        x = self.project(np.full(self.d, .1/self.k))
        # At each price update, discard inactive zero coordinates and re-open all profitable columns.
        keep = self.free.copy()
        best, rounds = None, []
        for tau in (.01, 5.e-4, 2.e-5, 1.e-6, 5.e-8, 2.e-9, 1.e-10):
            for _ in range(3):
                active = keep.copy()
                A = self.A[:, active]
                rows = (A > 0.).any(1)
                A, b = A[rows], self.B[rows]

                def expand(y):
                    u = np.zeros(self.d)
                    u[active] = y
                    return u

                def fun(y):
                    v, grad = self.objective(expand(y), tau)
                    return v, grad[active]

                opt = minimize(fun, x[active], method="SLSQP", jac=True,
                               bounds=[(0., 1.)]*int(active.sum()),
                               constraints=[dict(type="ineq", fun=lambda y: b-A @ y, jac=lambda y: -A)],
                               options=dict(ftol=1.e-12, maxiter=300))
                x = self.project(expand(opt.x))
                row = self.bound(x, tau)
                row.update(columns=int(active.sum()), status=int(opt.status), steps=int(opt.nit))
                rounds.append(row)
                if best is None or row["gap"] < best["gap"]:
                    best = dict(x=x.copy(), **row)
                if best["gap"] < 5.e-8:
                    return dict(rounds=rounds, **best)
                _, grad = self.objective(x, tau)
                # A multiplier estimate is only a heuristic. Bounds always use the full feasible set.
                if hasattr(opt, "multipliers"):
                    reduced = grad+self.A[rows].T @ opt.multipliers
                    keep = self.free & ((x > 1.e-10) | (reduced <= 1.e-5))
                else:
                    keep = self.free.copy()
                if not (keep & ~active).any():
                    break
        return dict(rounds=rounds, **best)
