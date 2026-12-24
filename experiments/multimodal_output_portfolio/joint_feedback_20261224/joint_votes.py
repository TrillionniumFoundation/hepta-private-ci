"""Paired relative entropic risk over a product of initial-state simplices."""
import numpy as np
from scipy.optimize import linprog
from audience_transport import Coupling
from audience_utility import SPANS, rates, noise
from av_opt import ETA
from dates_opt import FEES
from resource_opt import C, require

ORDER = ("leak_fixed", "leak_forward", "lookup_forward_single", "lookup_forward_feedback",
         "roll_fixed", "roll_forward", "local_fixed", "local_forward")


def payload(outputs, amounts, target, scale, votes, w, group):
    """outputs [movie, seed, date, policy, content]. Preserve only positive vote cells."""
    n, seeds, steps, d, width = outputs.shape
    require(width == 378 and steps == 4 and amounts.shape == (n, seeds, 4, d, 4), "dimensions")
    law = Coupling(votes, w)
    error = (outputs-target[:, None, None, None])*np.sqrt(rates(scale))
    cells = np.array(np.unravel_index(law.index % 216, (6, 6, 6))).T
    linear, gram = [], []
    for j, (l, r) in enumerate(SPANS):
        z = error[..., l:r]
        gram.append(z @ z.swapaxes(-1, -2))
        if j == 0:
            linear.append(np.zeros((len(cells), seeds, 4, d)))
            continue
        p = outputs[..., r-6:r]
        avg = (p*target[:, None, None, None, r-6:r]).sum(-1)
        actual = p[law.parent, :, :, :, cells[:, j-1]]
        linear.append(.5*(avg[law.parent]-actual))
    cost = np.cumsum(amounts @ C, axis=2)
    expense = (FEES[None, None, :, None]+cost/16.)/256.
    return dict(gram=np.stack(gram, 3), linear=np.stack(linear, 3),
                law=law, noise=noise(target), group=group, expense=expense)


def take(data, mask):
    """Condition on initial information, preserving the original conditional probability measure."""
    old = data["law"]
    n = int(mask.sum())
    w = old.w[mask]
    v = np.zeros((n, 3, 6))
    # Preserve the response ordering by right-padding nonzero marginal categories.
    for j, i in enumerate(np.flatnonzero(mask)):
        for k, p in enumerate(old.laws[i]):
            v[j, k, :len(p)] = p
    cut = Coupling(v, w/w.sum())
    mass = old.parent
    hit = mask[mass]
    require(len(cut.parent) == int(hit.sum()) and np.allclose(cut.means, old.means[hit],
            atol=1.e-13, rtol=0.), "law restriction")
    return dict(law=cut, linear=data["linear"][hit], group=np.zeros(n, int),
                **{k: data[k][mask] for k in ("gram", "noise", "expense")})


class Problem:
    def __init__(self, data, feedback, width, robust):
        self.law = data["law"]
        self.noise = data["noise"]
        self.groups = 2 if feedback else 1
        self.tag = data["group"].astype(int) if feedback else np.zeros(len(self.law.w), int)
        self.g = self.tag[self.law.parent]
        self.width = width
        self.expense = data["expense"][..., :width]
        self.gram = data["gram"][..., :width, :width]
        self.linear = data["linear"][..., :width]
        self.robust = robust
        self.origin = np.tile(np.eye(width)[0], (self.groups, 1))
        self.base = self.moments(self.origin)[0]
        self.floor = float(self.law.w @ np.minimum.reduceat(self.base, self.law.origin))

    def moments(self, x, gradient=False):
        """Derivative of the averaged exponential, including response-specific worst-head ties."""
        i = self.law.parent
        z = x[self.tag]
        v = np.einsum("nsthij,nj->nsthi", self.gram, z)
        fixed = np.einsum("nsthi,ni->nsth", v, z)+self.noise[:, None, None]
        loss = fixed[i]+np.einsum("csthi,ci->csth", self.linear, x[self.g])
        fee = np.einsum("nsti,ni->nst", self.expense, z)
        y = 1.-loss.sum(3)/8.-loss.max(3)/2.-fee[i]
        exp = np.exp(-ETA*y)
        val = exp.mean((1, 2))
        if not gradient:
            return val, None
        active = loss == loss.max(3, keepdims=True)
        marginal = ETA*exp[:, :, :, None]*(.125+.5*active/active.sum(3, keepdims=True))
        price = np.einsum("csth,csthi->ci", marginal, self.linear)
        price += 2.*np.einsum("csth,csthi->ci", marginal, v[i])
        price += ETA*np.einsum("cst,csti->ci", exp, self.expense[i])
        return val, price/(exp.shape[1]*exp.shape[2])

    def evaluate(self, x, warm=1.):
        require(x.shape == self.origin.shape and abs(x.sum(1)-1.).max() < 1.e-10
                and x.min() >= 0., "portfolio")
        a, grad = self.moments(x, True)
        law = self.law
        r = law.expected(a)/law.expected(self.base)
        price = law.means
        lower = r
        bound = (np.inf if self.robust else r)
        steps, residual = 0, 0.
        if self.robust and not np.array_equal(a, self.base):
            r = max(r, warm)
            for _ in range(12):
                row, plan = law.maximize(a-r*self.base)
                upper = r+max(0., row["upper"])/self.floor
                if row["upper"] < 0.:
                    # A feasible trial ratio below the optimum will replace this next round.
                    upper = r
                bound = min(bound, upper)
                residual = max(residual, row["error"])
                ratio = law.expected(a, plan)/law.expected(self.base, plan)
                if ratio >= lower:
                    lower, price = ratio, plan
                steps += 1
                if bound-lower < 1.e-11:
                    break
                r = lower
        elif self.robust:
            bound = lower
        require(lower <= bound+1.e-11 and bound-lower <= 1.e-10, "quotient")
        multiplier = law.w[law.parent]*price/law.expected(self.base, price)
        slope = np.array([multiplier[self.g == k] @ grad[self.g == k] for k in range(self.groups)])
        intercept = lower-float((slope*x).sum())
        return dict(value=lower, upper=bound, lp=steps, residual=residual), intercept, slope


def solve(prob, tolerance=4.e-11, limit=320):
    """A primal policy and a convex combination of global lower support planes."""
    x = prob.origin.copy()
    shape = x.shape
    best, hi, lo = x.copy(), np.inf, -np.inf
    intercepts, rows = [], []
    eq = np.kron(np.eye(shape[0]), np.ones((1, shape[1])))
    total, residual = 0, 0.
    record = []
    for it in range(limit):
        r, offset, g = prob.evaluate(x, 1. if it == 0 else hi)
        total += r["lp"]
        residual = max(residual, r["residual"])
        if r["upper"] < hi:
            hi, best = r["upper"], x.copy()
        rows.append(g.ravel())
        intercepts.append(offset)
        # Remove constants along the simplex and solve for 10^4 times the deviation from one.
        planes = np.stack(rows).reshape(-1, *shape)
        base = planes[:, :, :1]
        scaled = ((planes-base)*1.e4).reshape(-1, x.size)
        rhs = (1.-np.asarray(intercepts)-base.sum((1, 2)))*1.e4
        result = linprog(np.r_[np.zeros(x.size), 1.], A_ub=np.column_stack([scaled, -np.ones(it+1)]),
                b_ub=rhs, A_eq=np.column_stack([eq, np.zeros(shape[0])]),
                b_eq=np.ones(shape[0]), bounds=[(0., None)]*x.size+[(None, None)], method="highs",
                options=dict(primal_feasibility_tolerance=1.e-10, dual_feasibility_tolerance=1.e-10))
        require(result.success, "portfolio master")
        u = (-result.ineqlin.marginals).clip(0.)
        require(u.sum() > 0., "dual")
        u /= u.sum()
        support = (u @ np.stack(rows)).reshape(shape)
        bound = float(u @ intercepts+support.min(1).sum())
        lo = max(lo, bound)
        record.append([lo, hi])
        require(lo <= hi+1.e-10, "valid bounds")
        if hi-lo <= tolerance:
            break
        x = result.x[:-1].reshape(shape).clip(0.)
        x /= x.sum(1, keepdims=True)
    require(lo > 0., "positive lower bound")
    return dict(x=best.tolist(), lower=lo, upper=hi, ratio_gap=max(0., hi-lo),
                gain=[-np.log(hi)/ETA, -np.log(lo)/ETA], steps=it+1, history=record,
                transports=total, residual=residual)
