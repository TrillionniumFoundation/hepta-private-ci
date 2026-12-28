"""Stopping with an unknown common response and a deadline hidden from the controller."""
from itertools import product
import numpy as np
from scipy.optimize import linprog
from av_opt import ETA
from resource_opt import require

FEES = (0, 1, 4)


def rules(t=0):
    if t == 3:
        return [(3,)]
    if t == 2:
        return [(2,), (3,)]
    children = rules(t+1)
    return [(t,)*(2**(2-t))]+[a+b for a, b in product(children, repeat=2)]


POLICY = np.array([a+b for a, b in product(rules(), repeat=2)], dtype=int)
CONSTANT = np.flatnonzero(np.ptp(POLICY, axis=1) == 0)
MASS = np.eye(4)[POLICY]


def propose(history, rule):
    """The supplied row is the history as of this date. No suffix is needed."""
    code = POLICY[rule]
    end = np.full(len(history), 3)
    for t in range(3):
        end[(end > t) & (code[history[:, t] << (2-t)] == t)] = t
    require(np.array_equal(end, code[history[:, 2]]), "causal policy")
    return end


def voluntary(moment):
    """[atoms, date] to [atoms, last date permitted]. Earlier forced deliveries are retained."""
    return (np.cumsum(moment, axis=1)+moment*np.arange(3, -1, -1))/4.


def bellman(cost):
    """cost[history at date 2, chosen end] already integrates over forced earlier deadlines."""
    require(cost.shape == (8, 4) and np.isfinite(cost).all(), "node costs")
    x = np.minimum(cost[:, 2], cost[:, 3])
    for t in (1, 0):
        half = x.reshape(-1, 2).sum(1)
        now = cost[:, t].reshape(len(half), -1).sum(1)
        x = np.minimum(now, half)
    all_costs = cost[np.arange(8), POLICY].sum(1)
    require(abs(all_costs.min()-x.sum()) < 1.e-11, "Bellman and enumeration")
    return all_costs


def interval(a, b):
    require(0 < a <= b+1.e-10, "ratio bracket")
    return dict(lower=float(a), upper=float(b), gain=[float(-np.log(b)/ETA), float(-np.log(a)/ETA)],
                gap=float(max(0., b-a)))


class Exit:
    def __init__(self, law, history, costs, fee):
        require(fee in FEES and costs.shape == (len(law.index), 4) and costs.min() > 0. and
                np.isfinite(costs).all() and history.shape == (len(law.w), 4)
                and history[:, 0].min() >= 0 and history[:, 0].max() <= 1
                and np.array_equal(history[:, 1:]//2, history[:, :-1]), "dimensions and filtration")
        self.law, self.history, self.fee = law, history, fee
        self.node = history[law.parent, 2]
        self.weight = law.w[law.parent]
        self.a = voluntary(costs*np.exp(np.arange(4)*(ETA*fee/256.)))
        self.b = self.a[:, 3]
        self.low = float(law.w @ np.minimum.reduceat(self.b, law.origin))
        self.high = float(law.w @ np.maximum.reduceat(self.b, law.origin))
        require(self.low > 0 and self.high >= self.low-1.e-11, "denominator")

    def price(self, p):
        z = p*self.weight
        values = np.column_stack([np.bincount(self.node, c*z, minlength=8) for c in self.a.T])
        return bellman(values)/(z @ self.b)

    def forecast(self, share):
        x = np.einsum("i,ijk->jk", share, MASS)
        return np.einsum("ij,ij->i", self.a, x[self.node])

    def independent(self, fixed):
        menu = CONSTANT if fixed else np.arange(len(POLICY))
        value = self.price(self.law.means)
        k = int(menu[value[menu].argmin()])
        return dict(policy=k, **interval(value[k], value[k]))

    def pure(self, fixed):
        """One feasible transport plan per date. Sum of the four dual gaps bounds every tree."""
        menu = CONSTANT if fixed else np.arange(len(POLICY))
        r, hi, lo = 1., 1., self.independent(fixed)["lower"]
        keep = int(CONSTANT[-1])
        log = []
        for _ in range(24):
            c = self.a-r*self.b[:, None]
            costs = np.zeros((8, 4))
            den = np.zeros_like(costs)
            gap = err = 0.
            for t in range(4):
                row, p = self.law.maximize(c[:, t])
                v = p*self.weight
                costs[:, t] = np.bincount(self.node, c[:, t]*v, minlength=8)
                den[:, t] = np.bincount(self.node, self.b*v, minlength=8)
                gap += row["gap"]
                err = max(err, row["error"])
            value = bellman(costs)
            k = int(menu[value[menu].argmin()])
            f = float(value[k])
            denominator = float(den[np.arange(8), POLICY[k]].sum())
            require(self.low-1.e-11 <= denominator <= self.high+1.e-11, "pasted coupling")
            lo = max(lo, r+f/(self.high if f >= 0. else self.low))
            cand = r+(f+gap)/(self.low if f+gap >= 0. else self.high)
            if cand < hi:
                hi, keep = cand, k
            log.append([r, k, f, denominator, gap, err, lo, hi])
            require(lo <= hi+1.e-10, "ratio bounds")
            if hi-lo < 5.e-11:
                break
            # Never allow a repeated tangent to stall progress.
            new = r+f/denominator
            r = new if lo <= new <= hi and abs(new-r) > 1.e-13 else .5*(lo+hi)
        require(hi-lo < 1.e-9, "pure convergence")
        return dict(policy=keep, history=log, **interval(lo, hi))

    def mixed(self, pure):
        """Each retained coupling gives a linear lower bound valid for all mixtures."""
        rows = [self.price(self.law.means)]
        best = np.zeros(len(POLICY))
        best[pure["policy"]] = 1.
        hi = pure["upper"]
        lo = float(rows[0].min())
        x = best.copy()
        log = []
        for _ in range(96):
            value = self.forecast(x)
            # Maximizing at the current finite game value yields a valid upper bound and a new cut.
            trial = float((np.array(rows) @ x).max())
            row, p = self.law.maximize(value-trial*self.b)
            cap = trial+max(0., row["upper"])/self.low
            if cap < hi:
                hi, best = cap, x.copy()
            rows.append(self.price(p))
            m = (np.array(rows)-1.)*1.e4
            c = np.r_[np.zeros(m.shape[1]), 1.]
            sol = linprog(c, A_ub=np.column_stack([m, -np.ones(len(rows))]), b_ub=np.zeros(len(rows)),
                          A_eq=np.array([np.r_[np.ones(m.shape[1]), 0.]]), b_eq=[1.],
                          bounds=[(0., None)]*m.shape[1]+[(None, None)], method="highs-ds",
                          options=dict(primal_feasibility_tolerance=1.e-10,
                                       dual_feasibility_tolerance=1.e-10))
            require(sol.success, "matrix game")
            x = sol.x[:-1].clip(0.)
            x /= x.sum()
            dual = (-sol.ineqlin.marginals).clip(0.)
            dual /= dual.sum()
            lo = max(lo, float((dual @ np.array(rows)).min()))
            log.append([lo, hi, trial, row["gap"], row["error"]])
            require(lo <= hi+1.e-10 and hi <= pure["upper"]+1.e-11, "mixed bounds")
            if hi-lo < 5.e-11:
                break
        require(hi-lo < 1.e-9, "mixed convergence")
        return dict(support=[[int(k), float(best[k])] for k in np.flatnonzero(best)],
                    history=log, **interval(lo, hi))

    def fit(self):
        one = self.pure(True)
        tree = self.pure(False)
        mix = self.mixed(tree)
        require(mix["lower"] <= tree["upper"]+1.e-10 and tree["lower"] <= one["upper"]+1.e-10,
                "action domains")
        return dict(independent=self.independent(False), fixed_independent=self.independent(True),
                    fixed_robust=one, robust=tree, mixed=mix)
