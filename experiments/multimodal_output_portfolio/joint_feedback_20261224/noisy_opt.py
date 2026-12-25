"""A binary symmetric deadline signal and two jointly optimized, fully executable responses."""
import math

import numpy as np
from scipy.linalg import block_diag
from scipy.optimize import linprog, minimize

from av_opt import ETA
from clock_opt import Clock, induced
from resource_opt import require


def channel(rate):
    require(0. <= rate <= .5, "flip probability")
    return np.array([[1.-rate]*3+[rate], [rate]*3+[1.-rate]])


def combine(ce, rate):
    kernel = channel(rate)
    moment = kernel*np.exp(-ETA*ce)
    z = moment.sum(0)
    return -np.log(z)/ETA, moment/z


def garble(plans, low, high):
    require(0. <= low <= high <= .5 and low < .5, "noise order")
    theta = (high-low)/(1.-2*low)
    return (1.-theta)*plans+theta*plans[::-1]


class Pair:
    def __init__(self, data, subset, target):
        self.spec = (subset, "dist", "feedback")
        self.p = p = Clock(data, self.spec)
        self.target = np.asarray(target)
        self.data = data
        self.A = block_diag(p.A, p.A)
        self.B = np.tile(p.B, 2)
        self.upper = np.tile(p.upper, 2)
        self.free = self.upper > 0.

    def assess(self, plans, rate, tau=0., exact=True):
        rows, grads, corrections = [], [], []
        for x in plans:
            v, w, q, g, alpha, *_ = self.p.details(x, 0. if exact else tau)
            rows.append(v)
            if exact and tau:
                diff = q-q.min(2, keepdims=True)
                u = np.exp(-diff/tau)
                alpha = u/u.sum(2, keepdims=True)
                corrections.append(.5*(w*(alpha*diff).sum(2)).sum(0))
            if tau:
                grads.append(self.p.support_rows(w, g, alpha))
        ce = np.stack(rows)
        v, beta = combine(ce, rate)
        slope = np.column_stack([a[:, None]*m for a, m in zip(beta, grads)]) if tau else None
        extra = (beta*np.array(corrections)).sum(0) if exact and tau else np.zeros(4)
        return v-self.target, slope, extra, ce, beta

    def bounds(self, x, rate, tau):
        raw, c, r, stages, beta = self.assess(x, rate, tau)
        z = x.ravel()
        matrix = np.block([[self.A, np.zeros((len(self.A), 1))], [-c, np.ones((4, 1))]])
        rhs = np.r_[self.B, raw+r-c @ z]
        lp = linprog(np.r_[np.zeros(len(z)), -1.], A_ub=matrix, b_ub=rhs, method="highs",
                     bounds=[*zip(np.zeros(len(z)), self.upper), (None, None)],
                     options=dict(primal_feasibility_tolerance=1.e-10,
                                  dual_feasibility_tolerance=1.e-10))
        require(lp.success, "linear support")
        price = np.maximum(0., -lp.ineqlin.marginals[-4:])
        price /= price.sum()
        dual = np.maximum(0., -lp.ineqlin.marginals[:-4])
        slope = price @ c
        remainder = dual @ self.B + np.maximum(0., slope-self.A.T @ dual) @ self.upper-slope @ z
        exposure = price @ raw-min(raw)
        require(min(remainder, exposure) >= -1.e-10 and max(r) <= tau*math.log(4.)/2+1.e-12,
                "bounds")
        loss = max(0., remainder)+max(0., exposure)+price @ r
        return dict(rate=rate, tau=tau, low=min(raw), high=min(raw)+loss, gap=loss,
                    raw=raw.tolist(), prices=price.tolist(), stages=stages.tolist(),
                    smooth=price @ r, slope=max(0., remainder), slack=max(0., exposure))

    def optimize(self, rate, initial, *, tight=False):
        free = self.free
        a = self.A[:, free]
        keep = (a > 0.).any(1)
        a, b = a[keep], self.B[keep]
        coeff = np.column_stack([-a, np.zeros(len(a))])
        x = np.stack([self.p.project(p) for p in initial])
        best = None
        log = []
        temps = (1.e-3, 2.e-5, 1.e-6, 5.e-8, 2.e-9, 1.e-10) if tight else \
                (1.e-4, 5.e-6, 2.e-7, 1.e-8)

        def restore(u):
            z = np.zeros_like(self.upper)
            z[free] = u[:-1]
            return z.reshape(2, -1)

        def objective(u):
            return -10.*u[-1], np.r_[np.zeros(len(u)-1), -10.]

        for temp in temps:
            cache = {}

            def trial(u):
                if not np.array_equal(u, cache.get("x")):
                    value, slope, *_ = self.assess(restore(u), rate, temp, False)
                    cache.update(x=u.copy(), c=np.r_[b-a @ u[:-1], value-u[-1]],
                                 jac=np.vstack([coeff, np.column_stack([slope[:, free], -np.ones(4)])]))
                return cache

            z = np.r_[x.ravel()[free], min(self.assess(x, rate, temp, False)[0])]
            opt = minimize(objective, z, jac=True, method="SLSQP",
                           constraints=[dict(type="ineq", fun=lambda u: trial(u)["c"],
                                             jac=lambda u: trial(u)["jac"])],
                           bounds=[(0., 1.)]*int(free.sum())+[(None, None)],
                           options=dict(maxiter=280, ftol=1.e-13 if tight else 1.e-11))
            x = np.stack([self.p.project(p) for p in restore(opt.x)])
            row = self.bounds(x, rate, temp)
            log.append(dict(steps=int(opt.nit), status=int(opt.status), low=row["low"],
                            high=row["high"], tau=temp))
            if best is None or row["gap"] < best["gap"]:
                best = dict(row, plans=x.copy())
            if best["gap"] < (2.e-8 if tight else 2.e-7):
                break
            if not tight and best["gap"] < 1.e-6 and (best["low"] > 1.e-6 or best["high"] < -1.e-6):
                break
        return dict(best, log=log)

    def independent(self, record, plans):
        # The marginal date price is tilted by the probability and value of each reply.
        beta = combine(np.array(record["stages"]), record["rate"])[1]
        coeff = beta*np.array(record["prices"])[None, :]
        details = []
        upper, improvement = 0., 0.
        for i, c in enumerate(coeff):
            if c.sum() <= 1.e-14:
                require(c.sum() == 0., "nonzero response")
                continue
            law = induced(c/c.sum(), np.array(record["stages"][i]))
            q = Clock(self.data, self.spec, law)
            value = q.value(plans[i])[0]
            response = q.fit()
            diff = response["value"]-value
            require(diff + response["gap"] >= -1.e-9, "response bound")
            details.append(dict(law=law.tolist(), mass=c.sum(), index=i,
                                gap=response["gap"], gain=diff))
            improvement += c.sum()*diff
            upper += c.sum()*(diff+response["gap"])
        require(improvement <= record["slope"]+record["smooth"]+1.e-8,
                "directional support")
        return dict(solutions=details, weighted_gain=improvement, weighted_upper=upper)
