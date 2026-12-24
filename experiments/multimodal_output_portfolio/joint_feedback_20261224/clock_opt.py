"""Finite-date minimax extension of the four-output problem, with explicit clock prices."""
import numpy as np
from scipy.optimize import linprog, minimize
from dates_opt import Allocation, SIG, SUBSETS, FEES
from av_opt import ETA
from resource_opt import require

OBJECTIVES = ("regret", "protect")
BASE = ("forward_single", "forward_dist_preset", "forward_dist_wait")


def choices():
    for subset in SUBSETS:
        yield subset+"_single", (subset, "dist", "single")
        for k in SIG:
            for mode in ("preset", "feedback"):
                yield f"{subset}_{k}_{mode}", (subset, k, mode)


def expected(y, w):
    low = y.min(0)
    h = w[:, None]*np.exp(-ETA*(y-low))
    s = h.sum(0)
    return low-np.log(s)/ETA, h/s


def induced(prices, values):
    # With this probability law the marginal weights of the random-horizon CE are prices.
    z = prices*np.exp(ETA*(values-values.max()))
    return z/z.sum()


def at_clock(values, distribution):
    y = values.min()
    return float(y-np.log(distribution @ np.exp(-ETA*(values-y)))/ETA)


class Clock(Allocation):
    def __init__(self, data, spec, distribution=None):
        subset, k, mode = spec
        super().__init__(data, subset, "fixed", k, mode)
        self.distribution = distribution
        if distribution is not None:
            require(distribution.min() >= 0. and abs(distribution.sum()-1.) < 1.e-12, "clock")
            # For a known deadline the suffix is immaterial. Use a zero suffix.
            end = np.flatnonzero(distribution)[-1]
            if end < 3:
                self.upper[4*(1+self.nodes[:, end].max()):] = 0.
                self.free = self.upper > 0

    def details(self, x, tau):
        q, g, cost = self.quality(x)
        floor = q.min(2)
        if tau:
            z = np.exp((floor[:, :, None]-q)/tau)
            norm = z.sum(2)
            alpha = z/norm[:, :, None]
            soft = floor-tau*np.log(norm)
        else:
            alpha = (q == floor[:, :, None]).astype(float)
            alpha /= alpha.sum(2, keepdims=True)
            soft = floor
        y = q.sum(2)/8.+soft/2.-(FEES+cost/16.)/256.
        values, w = expected(y, self.w)
        return values, w, q, g, alpha, y, cost

    def value(self, x, tau=0.):
        v, w, q, g, a, y, cost = self.details(x, tau)
        law = self.distribution
        score = at_clock(v, law)
        marginal = law*np.exp(-ETA*(v-score))
        return score, (w*marginal).ravel(), q.reshape(-1, 4), g, a.reshape(-1, 4), y, cost

    def support_rows(self, w, g, a):
        flat = a.reshape(-1, 4)
        return np.stack([self.gradient((w*m).ravel(), g, flat) for m in np.eye(4)])

    def certify(self, x, target, tau):
        v, w, q, g, _, _, _ = self.details(x, 0.)
        spread = q-q.min(2, keepdims=True)
        a = np.exp(-spread/tau)
        a /= a.sum(2, keepdims=True)
        extra = .5*(w*(a*spread).sum(2)).sum(0)
        c = self.support_rows(w, g, a)
        h = v-target + extra
        matrix = np.block([[self.A, np.zeros((len(self.A), 1))], [-c, np.ones((4, 1))]])
        rhs = np.r_[self.B, h-c @ x]
        lp = linprog(np.r_[np.zeros(self.d), -1.], A_ub=matrix, b_ub=rhs, method="highs",
                     bounds=[*zip(np.zeros(self.d), self.upper), (None, None)],
                     options=dict(primal_feasibility_tolerance=1.e-10, dual_feasibility_tolerance=1.e-10))
        require(lp.success, "clock support")
        price = np.maximum(0., -lp.ineqlin.marginals[-4:])
        require(price.sum() > 0., "simplex")
        price /= price.sum()
        dual = np.maximum(0., -lp.ineqlin.marginals[:-4])
        slope = price @ c
        tangent = dual @ self.B + np.maximum(0., slope-self.A.T @ dual) @ self.upper - slope @ x
        value = min(v-target)
        excess = price @ (v-target)-value
        correction = price @ extra
        require(tangent >= -1.e-10 and excess >= -1.e-10 and correction <= .5*tau*np.log(4.)+1.e-12,
                "valid dual")
        tangent, excess = max(0., tangent), max(0., excess)
        return dict(tau=tau, ce=v.tolist(), value=value, slope=tangent, exposure=excess,
                    smooth=correction, gap=tangent+excess+correction, prices=price.tolist(),
                    law=induced(price, v).tolist())

    def robust(self, target, start):
        require(self.distribution is None and target.shape == (4,), "objective")
        x = self.project(start)
        free = self.free
        A = self.A[:, free]
        keep = (A > 0.).any(1)
        A, B = A[keep], self.B[keep]
        const = np.column_stack([-A, np.zeros(len(A))])
        rounds = []
        best = None

        def expand(z):
            y = np.zeros(self.d)
            y[free] = z[:-1]
            return y

        def goal(z):
            return -10.*z[-1], np.r_[np.zeros(len(z)-1), -10.]

        for tau in (.01, 5.e-4, 2.e-5, 1.e-6, 5.e-8, 2.e-9):
            cache = {}

            def compute(z):
                if not np.array_equal(z, cache.get("point")):
                    u = expand(z)
                    v, w, _, g, a, *_ = self.details(u, tau)
                    slope = self.support_rows(w, g, a)[:, free]
                    cache.update(point=z.copy(), fun=np.r_[B-A @ z[:-1], v-target-z[-1]],
                                 jac=np.vstack([const, np.column_stack([slope, -np.ones(4)])]))
                return cache

            z = np.r_[x[free], np.min(self.details(x, tau)[0]-target)]
            result = minimize(goal, z, jac=True, method="SLSQP",
                              constraints=[dict(type="ineq", fun=lambda z: compute(z)["fun"],
                                                jac=lambda z: compute(z)["jac"])],
                              bounds=[(0., 1.)]*int(free.sum())+[(None, None)],
                              options=dict(maxiter=280, ftol=1.e-12))
            x = self.project(expand(result.x))
            row = self.certify(x, target, tau)
            row.update(steps=int(result.nit), status=int(result.status))
            rounds.append(row)
            if best is None or best["gap"] > row["gap"]:
                best = dict(**row, x=x.copy())
            if best["gap"] < 1.e-7:
                break
        return dict(rounds=rounds, **best)
