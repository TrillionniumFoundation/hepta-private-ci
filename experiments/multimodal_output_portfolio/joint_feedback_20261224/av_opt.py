"""Continuous allocation, exact finite-law value and a linear upper bound without epigraph rows."""
import math
import numpy as np
from scipy.optimize import linprog, minimize

from resource_opt import C, aggregate, require
from downside import SCALE, weight

RISKS = ("neutral", "fixed", "forward")
MODES = ("single", "preset", "feedback", "distance", "early")
ETA = .25


def cases():
    for risk in RISKS:
        for mode in ("single", "early", "distance"):
            yield f"{mode}_{risk}", ("distance" if mode == "distance" else "raw", mode, risk)
        for k in ("raw", "phase", "hx"):
            for mode in ("preset", "feedback"):
                yield f"{k}_{mode}_{risk}", (k, mode, risk)


def downside(p, y, lam):
    """Full atom regression in innovation coordinates. No dense covariance factor."""
    mu = p @ y
    d = (mu-y).clip(0.)
    sigma = math.sqrt(SCALE**2 + p @ (d*d))
    return mu - lam*(sigma-SCALE), p*(1. + (lam/sigma)*(d - p @ d))


class Tree:
    def __init__(self, w, groups):
        require(w.min() > 0 and abs(w.sum()-1.) < 1.e-11 and
                np.isin(groups, np.arange(4)).all(), "law")
        self.w = w
        self.children = []
        roots = []
        for j in (0, 1):
            pref = (.5+j)/2.
            sub, mass = [], []
            for k in (0, 1):
                row = np.flatnonzero(groups == 2*j+k)
                if len(row):
                    m = w[row].sum()
                    mass.append(m)
                    sub.append((row, w[row]/m, weight((pref+k)/2., "forward")))
            if sub:
                roots.append(sum(mass))
                self.children.append((sub, np.array(mass)/sum(mass), weight(pref, "forward")))
        self.root = np.array(roots)

    def value(self, y, risk):
        if risk != "forward":
            require(risk in RISKS, "criterion")
            return aggregate(y, self.w, ETA if risk == "fixed" else 0.)
        grad, parents = np.empty_like(y), []
        for sub, u, lam in self.children:
            vals = []
            for ix, p, wl in sub:
                v, grad[ix] = downside(p, y[ix], wl)
                vals.append(v)
            v, g = downside(u, np.array(vals), lam)
            parents.append(v)
            for (ix, *_), a in zip(sub, g, strict=True):
                grad[ix] *= a
        v, g = downside(self.root, np.array(parents), weight(.5, "forward"))
        for (sub, *_), a in zip(self.children, g, strict=True):
            for ix, *_ in sub:
                grad[ix] *= a
        require(grad.min() >= 0. and abs(grad.sum()-1.) < 1.e-10, "monotone marginal")
        return v, grad


class Portfolio:
    def __init__(self, data, kind, mode, risk):
        self.gram = q = data["q"]
        self.w = data["w"]
        self.events = Tree(self.w, data["raw"])
        self.risk = risk
        self.mode = mode
        n = len(q)
        require(q.shape == (n, 4, 3, 3) and np.isfinite(q).all() and
                abs(q-q.swapaxes(-1, -2)).max() < 1.e-10 and
                np.linalg.eigvalsh(q).min() >= -1.e-10, "positive semidefinite")
        na, nb = dict(single=(1, 1), early=(1, 1), preset=(2, 2), feedback=(2, 4),
                      distance=(1, 4))[mode]
        self.d = d = 4*(na+nb)
        self.upper = np.ones(d)
        if mode == "early":
            self.upper[4:] = 0.
        g = data[kind]
        require(np.isin(g, np.arange(4)).all() and (kind == "distance") == (mode == "distance"),
                "history bin")
        # Only histories observable at each decision index the corresponding variables.
        self.index = np.stack([4*(g//(4//na)), 4*(na + g//(4//nb))], 1)[:, None, :] \
            + np.arange(4)[None, :, None]
        self.flat = self.index.ravel()
        blocks = np.eye(d).reshape(-1, 4, d)
        a, b = [], []
        for j in range(nb):
            mix = blocks[j*na//nb] + blocks[na+j]
            a.extend([*mix, C @ mix])
            b.extend([1., 1., 1., 1., 15.])
        self.A, self.B = map(np.asarray, (a, b))
        self.visible = q[:, :, :2, :2]
        self.offset = q[:, :, :2, 2]
        self.null = q[:, :, 2, 2]

    def project(self, x):
        u = np.clip(x, 0., self.upper)
        return u/(max(1., (self.A @ u / self.B).max())*(1.+2.e-15))

    def quality(self, x):
        pair = x[self.index]
        h = np.einsum("...ij,...j->...i", self.visible, pair)
        q = 1.-self.null - np.einsum("...i,...i->...", h+2*self.offset, pair)
        cost = pair.sum(2) @ C
        return q, -2*(h+self.offset), cost

    def value(self, x, tau=0.):
        q, g, cost = self.quality(x)
        worst = q.min(1)
        if tau:
            exp = np.exp((worst[:, None]-q)/tau)
            norm = exp.sum(1)
            alpha = exp/norm[:, None]
            soft = worst - tau*np.log(norm)
        else:
            alpha = (q == worst[:, None]).astype(float)
            alpha /= alpha.sum(1, keepdims=True)
            soft = worst
        net = q.sum(1)/8 + soft/2 - (1.+cost/16)/256
        v, w = self.events.value(net, self.risk)
        return v, w, q, g, alpha, net, cost

    def gradient(self, w, g, alpha):
        a = (1./8.+alpha*.5)[:, :, None]*g - C[None, :, None]/4096.
        return np.bincount(self.flat, (a*w[:, None, None]).ravel(), minlength=self.d)

    def objective(self, x, tau):
        v, w, _, g, alpha, *_ = self.value(x, tau)
        return -100*v, -100*self.gradient(w, g, alpha)

    def bound(self, x, tau):
        # Differentiate the exact law at the true minimum. Any simplex mixture
        # supports the minimum from above with a computable intercept adjustment.
        v, w, q, g, _, *_ = self.value(x)
        gap = q - q.min(1)[:, None]
        a = np.exp(-gap/tau)
        a /= a.sum(1, keepdims=True)
        correction = .5*(w @ (a*gap).sum(1))
        c = self.gradient(w, g, a)
        lp = linprog(-c, A_ub=self.A, b_ub=self.B, bounds=list(zip(np.zeros(self.d), self.upper)),
                     method="highs", options=dict(primal_feasibility_tolerance=1.e-10,
                                                   dual_feasibility_tolerance=1.e-10))
        require(lp.success, "upper support")
        dual = np.maximum(0., -lp.ineqlin.marginals)
        displ = dual @ self.B + np.maximum(0., c-self.A.T @ dual) @ self.upper - c @ x
        require(correction >= -1.e-12 and displ >= -1.e-10 and
                correction <= .5*tau*math.log(4.) + 1.e-13, "dual")
        return dict(value=float(v), correction=float(correction), linear=float(max(0., displ)),
                    gap=float(correction+max(0., displ)), tau=tau)

    def fit(self):
        x = self.project(np.full(self.d, .15))
        rounds = []
        best = None
        for tau in (1.e-2, 5.e-4, 2.e-5, 1.e-6, 5.e-8, 2.e-9, 1.e-10):
            fit = minimize(self.objective, x, args=(tau,), method="SLSQP", jac=True,
                           bounds=list(zip(np.zeros(self.d), self.upper)),
                           constraints=[dict(type="ineq", fun=lambda z: self.B-self.A @ z,
                                             jac=lambda z: -self.A)],
                           options=dict(ftol=1.e-13, maxiter=500))
            x = self.project(fit.x)
            row = self.bound(x, tau)
            row.update(status=int(fit.status), steps=int(fit.nit))
            rounds.append(row)
            if best is None or row["gap"] < best["gap"]:
                best = dict(x=x.copy().tolist(), **row)
            if best["gap"] < 1.e-8:
                break
        return dict(rounds=rounds, **best)
