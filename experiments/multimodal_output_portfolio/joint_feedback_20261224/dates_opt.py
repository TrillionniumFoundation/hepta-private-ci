"""Four-date utility, exact marginal propagation, compressed gradients and global bounds."""
import math

import numpy as np
from scipy.optimize import minimize

from av_opt import ETA, Portfolio
from dates_data import SIG, SUBSETS
from downside import SCALE
from resource_opt import C, aggregate, require

FEES = np.array([0., .25, .5, 1.])
RISKS = ("fixed", "neutral", "forward", "final")
TIMING = {"uniform": np.full(4, .25), "final": np.eye(4)[3]}


def choices():
    for subset in SUBSETS:
        for risk in RISKS:
            yield f"{subset}_{risk}_single", (subset, risk, "dist", "single")
            for kind in SIG:
                for mode in ("preset", "wait", "feedback"):
                    yield f"{subset}_{risk}_{kind}_{mode}", (subset, risk, kind, mode)


class Conditional:
    """One value per positive-probability information set, one adjoint per child."""
    def __init__(self, ids, mass, lam):
        self.ids = ids
        self.lam = np.asarray(lam)
        self.mass = np.bincount(ids, mass)
        require(self.mass.min() > 0. and self.lam.shape == self.mass.shape, "events")
        self.p = mass / self.mass[ids]

    def __call__(self, y):
        i, p = self.ids, self.p
        m = np.bincount(i, p*y)
        d = np.maximum(m[i]-y, 0.)
        s = np.sqrt(SCALE**2 + np.bincount(i, p*d*d))
        a = p*(1. + (self.lam/s)[i]*(d-np.bincount(i, p*d)[i]))
        return m-self.lam*(s-SCALE), a


class Process:
    """Reveal signals, act, then deliver or continue. No access to the stopping draw."""
    def __init__(self, data):
        self.w = w = data["w"]
        require(w.min() > 0. and abs(w.sum()-1) < 1.e-11, "population")
        self.index, self.end, self.reveal, self.expire = [], [], [], []
        prev = np.zeros(len(w), int)
        pref = np.full(len(w), .5)
        previous_lam = np.array([.2])
        for t in range(4):
            signals = np.stack([data[k][:, t] for k in SIG], 1)
            if t:
                require(np.array_equal(signals//2, before), "nested histories")
            before = signals
            _, representatives, ix = np.unique(signals, axis=0, return_index=True,
                                               return_inverse=True)
            require(np.array_equal(prev[representatives][ix], prev), "ancestry")
            self.index.append(ix)
            pref = (pref + data["dist"][:, t]%2)/2.
            lam = .08+.24*pref[representatives]
            leaf = Conditional(ix, w, lam)
            reveal = Conditional(prev[representatives], leaf.mass, previous_lam)
            self.end.append(leaf)
            self.reveal.append(reveal)
            if t < 3:
                # A uniformly distributed delivery index has hazard 1/(4-t) at date t.
                h = 1./(4-t)
                self.expire.append(Conditional(np.repeat(np.arange(len(lam)), 2),
                                      np.tile([h, 1.-h], len(lam)), lam))
            prev, previous_lam = ix, lam

    def value(self, y, risk):
        if risk != "forward":
            require(risk in RISKS, "risk")
            if risk == "final":
                v, w = aggregate(y[:, 3], self.w, ETA)
                g = np.zeros_like(y)
                g[:, 3] = w
                return v, g
            v, w = aggregate(y.ravel(), np.repeat(self.w/4, 4), ETA if risk == "fixed" else 0.)
            return v, w.reshape(y.shape)
        records = []
        for t in reversed(range(4)):
            terminal, dl = self.end[t](y[:, t])
            if t == 3:
                z, take, go = terminal, np.ones_like(terminal), None
            else:
                z, adj = self.expire[t](np.column_stack([terminal, continuation]).ravel())
                take, go = adj[::2], adj[1::2]
            continuation, dr = self.reveal[t](z)
            records.append((t, dl, dr, take, go))
        g = np.empty_like(y)
        incoming = np.ones(1)
        for t, dl, dr, take, go in reversed(records):
            marginal = dr * incoming[self.reveal[t].ids]
            g[:, t] = dl * (marginal*take)[self.index[t]]
            if t < 3:
                incoming = marginal*go
        require(g.min() > 0. and abs(g.sum()-1.) < 1.e-11, "positive time weights")
        return float(continuation[0]), g


def future(x):
    return np.cumsum(x[:, ::-1], 1)[:, ::-1]


class Allocation:
    # The same exposed-head support function applies to any affine action map.
    bound = Portfolio.bound
    objective = Portfolio.objective
    project = Portfolio.project

    def __init__(self, data, subset, risk, kind, mode):
        self.mode, self.risk = mode, risk
        self.events = Process(data)
        self.w = data["w"]
        g = data[kind]
        self.n = len(g)
        require(subset in SUBSETS and risk in RISKS and kind in SIG and
                mode in ("single", "preset", "wait", "feedback"), "choice")
        require(g.shape == (self.n, 4) and np.all(g >= 0) and
                np.all(g < 2**np.arange(1, 5)), "signals")
        # Address each date using its observed prefix. Every 4-bit history has a budget.
        count = {"single": [1]*4, "preset": [2]*4, "wait": [2, 4, 8, 16],
                 "feedback": [2, 4, 8, 16]}[mode]
        start = np.cumsum([0, *count[:-1]])
        self.nodes = start+g//(2**np.arange(1, 5)//count)
        d = 4*sum(count)
        self.d = d
        self.upper = np.ones(d)
        if subset == "script":
            self.upper[::4] = 0.
        if mode == "wait":
            self.upper[:4*start[-1]] = 0.
        self.free = self.upper > 0
        address = start+np.arange(count[-1])[:, None]//(count[-1]//np.array(count))
        self.path = address
        plans = np.eye(d).reshape(-1, 4, d)[address].sum(1)
        self.A = np.concatenate([plans, (C @ plans)[:, None]], 1).reshape(-1, d)
        self.B = np.tile([1., 1., 1., 1., 15.], len(plans))
        self.low = np.tril(data["q"][:, :, :4, :4], -1)
        self.diag = data["q"][:, :, np.arange(4), np.arange(4)]
        self.cross = data["q"][:, :, :4, 4]
        self.prior = data["q"][:, :, 4, 4]
        require(np.linalg.eigvalsh(data["q"]).min() >= -1.e-10, "convex loss")
        self.index = (4*self.nodes[:, :, None]+np.arange(4)).ravel()

    def increments(self, x):
        return x.reshape(-1, 4)[self.nodes]

    def quality(self, x):
        a = self.increments(x)
        z = a.transpose(0, 2, 1)
        prev = self.cross + np.einsum("nmij,nmj->nmi", self.low, z)
        change = z*(2*prev+self.diag*z)
        q = 1.-self.prior[:, :, None] - np.cumsum(change, 2)
        spend = np.cumsum(a @ C, axis=1)
        return q.transpose(0, 2, 1), (z, prev+self.diag*z), spend

    def value(self, x, tau=0.):
        q, g, cost = self.quality(x)
        q = q.reshape(-1, 4)
        lo = q.min(1)
        if tau:
            k = np.exp((lo[:, None]-q)/tau)
            s = k.sum(1)
            mix = k/s[:, None]
            soft = lo - tau*np.log(s)
        else:
            mix = (q == lo[:, None]).astype(float)
            mix /= mix.sum(1, keepdims=True)
            soft = lo
        y = (q.sum(1)/8+soft/2).reshape(self.n, 4) - (FEES+cost/16.)/256.
        v, adj = self.events.value(y, self.risk)
        return v, adj.ravel(), q, g, mix, y, cost

    def gradient(self, w, g, alpha):
        a, s = g
        u = future((w[:, None]*(.125+.5*alpha)).reshape(self.n, 4, 4)).transpose(0, 2, 1)
        j = -2.*(u*s+np.einsum("nmij,nmi->nmj", self.low, u*a))
        charge = future(w.reshape(self.n, 4))[:, None, :]*C[None, :, None]/4096.
        return np.bincount(self.index, (j-charge).transpose(0, 2, 1).ravel(), minlength=self.d)

    def fit(self, initial=None, temperatures=(.01, 5.e-4, 2.e-5, 1.e-6, 5.e-8, 2.e-9)):
        x = self.project(np.full(self.d, .10) if initial is None else initial)
        active = self.free
        A = self.A[:, active]
        keep = (A > 0.).any(1)
        A, B = A[keep], self.B[keep]

        def expand(y):
            full = np.zeros(self.d)
            full[active] = y
            return full

        def fun(y, temp):
            v, grad = self.objective(expand(y), temp)
            return v, grad[active]

        rounds, best = [], None
        for tau in temperatures:
            ans = minimize(fun, x[active], args=(tau,), method="SLSQP", jac=True,
                           bounds=[(0., 1.)]*int(active.sum()),
                           constraints=[dict(type="ineq", fun=lambda y: B-A @ y, jac=lambda y: -A)],
                           options=dict(maxiter=360, ftol=1.e-12))
            x = self.project(expand(ans.x))
            row = self.bound(x, tau)
            row.update(status=int(ans.status), steps=int(ans.nit))
            rounds.append(row)
            if best is None or row["gap"] < best["gap"]:
                best = dict(x=x.copy(), **row)
            if best["gap"] < 5.e-8:
                break
        return dict(rounds=rounds, **best)
