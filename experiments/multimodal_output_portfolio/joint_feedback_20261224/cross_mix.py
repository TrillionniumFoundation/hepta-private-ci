"""Pathwise convex aggregation with a global tangent bound and exact one-sided pricing at no change."""
import numpy as np
from scipy.optimize import linprog
from av_data import CUTS
from av_opt import ETA
from bank_opt import deliver
from dates_opt import FEES
from resource_opt import C, require

ORDER = ("hold", "single_fixed", "single_forward", "single_floor",
         "feedback_fixed", "feedback_forward", "feedback_floor")


def combine(a, x):
    return np.einsum("nkthc,k->nthc", a, x)


def bundle(oracle, d, steps=240, tol=2.e-9):
    """Maximize a concave function on a simplex, given value and any supporting plane at a point."""
    vertex = np.eye(d)[0]
    upper, lower, cuts, count = np.inf, -np.inf, [], 0
    candidate = vertex.copy()
    best = candidate.copy()
    warnings = 0
    for it in range(steps):
        value, planes = oracle(candidate)
        if value > lower:
            lower, best = float(value), candidate.copy()
        cuts.extend(planes)
        support = np.asarray(cuts)
        # Each row stores the values of one affine majorant at all simplex vertices.
        result = linprog(np.r_[np.zeros(d), -1.], A_ub=np.column_stack((-support, np.ones(len(cuts)))),
                         b_ub=np.zeros(len(cuts)), A_eq=np.r_[np.ones(d), 0.][None], b_eq=[1.],
                         bounds=[(0., None)]*d+[(None, None)], method="highs",
                         options=dict(primal_feasibility_tolerance=1.e-10,
                                      dual_feasibility_tolerance=1.e-10))
        if not result.success:
            warnings += 1
            result = linprog(np.r_[np.zeros(d), -1.],
                             A_ub=np.column_stack((-support, np.ones(len(cuts)))),
                             b_ub=np.zeros(len(cuts)), A_eq=np.r_[np.ones(d), 0.][None], b_eq=[1.],
                             bounds=[(0., None)]*d+[(None, None)], method="highs-ipm")
        require(result.success, "support master")
        price = (-result.ineqlin.marginals).clip(0.)
        require(price.sum() > 0., "constraint mix")
        price /= price.sum()
        cap = float((price @ support).max())
        if cap < upper:
            upper = cap
            count = int((price > 1.e-10).sum())
        if upper-lower <= tol:
            break
        candidate = result.x[:d].clip(0.)
        candidate /= candidate.sum()
    require(upper >= lower-1.e-10 and np.isfinite(lower), "support interval")
    return dict(value=lower, upper=upper, gap=max(0., upper-lower), x=best.tolist(), steps=it+1,
                lines=len(cuts), prices=count, retries=warnings)


class Mix:
    def __init__(self, data, orders, objective):
        self.kind = objective
        self.d = orders.shape[1]
        self.anchor = np.eye(self.d)[0]
        require(objective in ("fixed", "floor") and orders.shape[2:] == (4, 4, 3), "mix shape")
        scale = data["scale"]
        errors, expenses = [], []
        for part in orders.transpose(1, 0, 2, 3, 4):
            _, loss, paid, out = deliver(data["prior"], data["y"], data["offers"], part, scale)
            errors.append(out-data["y"][:, None])
            expenses.append((FEES+paid/16.)/256.)
        self.expense = np.stack(expenses, -1).reshape(-1, self.d)
        err = np.stack(errors, 2).reshape(-1, self.d, 171)
        grams = []
        for i, (l, r) in enumerate(zip(CUTS, CUTS[1:])):
            z = err[:, :, l:r]
            grams.append((z @ z.transpose(0, 2, 1))/((r-l if i else 2.)*scale[i]))
        self.gram = np.stack(grams, 1)
        ids = np.repeat(data["ids"], 4)
        if self.kind == "fixed":
            self.law = np.repeat(data["w"], 4)[None]/4.
        else:
            membership = (np.unique(ids)[:, None] == ids)
            self.law = membership/membership.sum(1, keepdims=True)
        self.initial, self.weights, self.q0, self.dq0 = self.state(self.anchor)
        self.ties = self.q0 == self.q0.min(1, keepdims=True)

    def state(self, x):
        v = np.einsum("nhjk,k->nhj", self.gram, x)
        q = 1.-np.einsum("nhj,j->nh", v, x)
        net = q.sum(1)/8.+q.min(1)/2.-self.expense @ x
        z = -ETA*net
        peak = z.max()
        weights = self.law*np.exp(z-peak)
        mass = weights.sum(1)
        values = -(np.log(mass)+peak)/ETA
        return values, weights/mass[:, None], q, -2.*v

    def planes(self, x):
        values, weights, q, dq = self.state(x)
        price = dq.sum(1)/8.+.5*dq[np.arange(len(q)), q.argmin(1)]-self.expense
        slope = weights @ price
        if self.kind == "floor":
            values -= self.initial
        return float(values.min()), slope+(values-slope @ x)[:, None]

    def direction(self, x):
        # At a tie, the right derivative is the minimum over the previously active heads only.
        change = np.einsum("nhj,j->nh", self.dq0, x-self.anchor)
        active = np.where(self.ties, change, np.inf).argmin(1)
        price = self.dq0.sum(1)/8.+.5*self.dq0[np.arange(len(active)), active]-self.expense
        slope = self.weights @ price
        affine = slope-(slope @ self.anchor)[:, None]
        return float((affine @ x).min()), affine

    def fit(self):
        direction = bundle(self.direction, self.d)
        result = bundle(self.planes, self.d)
        base = self.planes(self.anchor)[0]
        require(direction["upper"] >= -1.e-10 and result["value"] >= base-1.e-10
                and result["value"] <= base+direction["upper"]+1.e-10, "one-sided price")
        return dict(**result, initial=base, direction=direction,
                    ties=int((self.ties.sum(1) > 1).sum()))
