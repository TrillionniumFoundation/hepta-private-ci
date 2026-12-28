"""An admissible full neural policy plus a dynamically retained fraction and outside orders."""
from itertools import product
import math
import numpy as np
from scipy.optimize import linprog

from av_opt import ETA
from bank_opt import Bank, design
from dates_opt import future
from resource_opt import C, aggregate, require


def tasks():
    for spec in product(("ordinary", "script"), ("L", "H"), ("single", "feedback"),
                        ("fixed", "forward", "floor")):
        yield "_".join(spec), spec


def minimum(values, tau):
    diff = values-values.min(axis=-1, keepdims=True)
    if tau:
        e = np.exp(-diff/tau)
        total = e.sum(axis=-1, keepdims=True)
        return values.min(axis=-1)-tau*np.log(total[..., 0]), e/total
    active = (diff == 0.).astype(float)
    return values.min(axis=-1), active/active.sum(axis=-1, keepdims=True)


def constraints(A, B, path, count):
    # Repeat each physical constraint for each possible date of worst-case use.
    kept = np.eye(count)[path]
    gamma = B.reshape(-1, 5, 1, 1)*kept[:, None]
    return np.column_stack((np.repeat(A, 4, axis=0), gamma.reshape(-1, count))), np.repeat(B, 4)


class Reserve(Bank):
    def __init__(self, data, subset, anchor, mode, objective):
        gram = design(data["prior"], data["y"], data["offers"], data["scale"])
        super().__init__(data, subset, "fixed" if objective == "floor" else objective, mode, "RLH", gram)
        self.kind = objective
        self.slot = "RLH".index(anchor)
        self.reference = data["shadow"][:, :, self.slot-1]
        self.cut = self.d
        self.size = self.d//12
        self.compact, b = constraints(self.compact, self.B, self.path, self.size)
        self.A, self.B = constraints(self.A, self.B, self.path, self.size)
        require(np.array_equal(b, self.B), "same domain")
        self.upper = np.r_[self.upper, np.ones(self.size)]
        self.limit = np.r_[self.limit, np.ones(self.size)]
        self.free = self.upper > 0.
        self.d += self.size
        self.hold = np.r_[np.zeros(self.cut), np.ones(self.size)]
        self.people, self.person, self.sizes = np.unique(data["ids"], return_inverse=True, return_counts=True)
        self.base = np.zeros(len(self.people))
        self.base = self.individual(super().value(self.hold)[5])[0]
        require(abs(self.violation(self.hold)) < 1.e-11, "full retention")

    def violation(self, x):
        return float(max((self.A @ x-self.B).max(), (x-self.upper).max(), -x.min()))

    def increments(self, x):
        a = x[:self.cut].reshape(self.size, 4, 3)[self.nodes]
        gamma = x[self.cut:][self.nodes]
        a[:, :, :, self.slot] += gamma[:, :, None]*self.reference
        return a

    def individual(self, y):
        # Equal recordings within a person, equal dates within a recording.
        z = -ETA*y
        shift = z.max()
        w = np.exp(z-shift)
        mass = np.bincount(self.person, w.sum(1), minlength=len(self.people))
        ce = -(np.log(mass/(4*self.sizes))+shift)/ETA
        return ce, w/mass[self.person, None]

    def value(self, x, tau=0.):
        v, w, q, g, a, y, cost = super().value(x, tau)
        if self.kind == "floor":
            ce, local = self.individual(y)
            v, prices = minimum(ce-self.base, tau)
            w = (prices[self.person, None]*local).ravel()
        return v, w, q, g, a, y, cost

    def gradient(self, w, g, alpha):
        z, prev = g
        u = future((w[:, None]*(.125+.5*alpha)).reshape(self.n, 4, 4)).transpose(0, 2, 1)
        u = np.repeat(u, self.k, 2)
        v = -2.*(u*prev+np.einsum("nmij,nmi->nmj", self.low, u*z))
        due = future(w.reshape(self.n, 4))[:, :, None]*C[None, None, :]/4096.
        m = v.reshape(self.n, 4, 4, self.k).transpose(0, 2, 1, 3)-due[:, :, :, None]
        phi = (m[:, :, :, self.slot]*self.reference).sum(2)
        return np.r_[np.bincount(self.index, m.ravel(), minlength=self.cut),
                     np.bincount(self.nodes.ravel(), phi.ravel(), minlength=self.size)]

    def price(self, c):
        r = np.r_[c[:self.cut].reshape(-1, 3).max(1).clip(0.), c[self.cut:]]
        lp = linprog(-r, A_ub=self.compact, b_ub=self.B,
                     bounds=list(zip(np.zeros_like(r), self.limit)), method="highs",
                     options=dict(primal_feasibility_tolerance=1.e-10,
                                  dual_feasibility_tolerance=1.e-10))
        require(lp.success, "support")
        dual = np.maximum(0., -lp.ineqlin.marginals)
        hi = self.B @ dual + (r-self.compact.T @ dual).clip(0.) @ self.limit
        return float(hi), float(hi+lp.fun)

    def bound(self, x, tau):
        value, w, q, g, _, y, _ = self.value(x)
        _, alpha = minimum(q, tau)
        individual = 0.
        if self.kind == "floor":
            ce, local = self.individual(y)
            adv = ce-self.base
            _, prices = minimum(adv, tau)
            w = (prices[self.person, None]*local).ravel()
            individual = float(prices @ (adv-adv.min()))
        correction = float(.5*(w @ (alpha*(q-q.min(1, keepdims=True))).sum(1)))
        c = self.gradient(w, g, alpha)
        cover, residual = self.price(c)
        drift = float(cover-c @ x)
        require(correction >= -1.e-12 and individual >= -1.e-12 and drift >= -1.e-10
                and abs(residual) < 1.e-8 and correction <= .5*tau*math.log(4.)+1.e-12
                and individual <= tau*math.log(len(self.people))+1.e-12, "support bound")
        return dict(value=float(value), correction=correction, actor=individual, linear=max(0., drift),
                    gap=correction+individual+max(0., drift), tau=tau, lp_error=residual)
