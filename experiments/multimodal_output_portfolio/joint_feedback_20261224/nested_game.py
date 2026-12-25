"""Shared unknown viewer law, observed nondecreasing risk, and a single hidden root randomization."""
import numpy as np
from scipy.optimize import linprog
from av_opt import ETA
from exit_tree import CONSTANT, POLICY
from resource_opt import require

WIDTHS = (2, 4, 8, 16)
BLOCK = [slice(n-2, 2*n-2) for n in WIDTHS]


def coefficients(adaptive):
    parent = np.array([ETA])
    result = []
    for n in WIDTHS:
        rate = np.repeat(parent, 2)
        if adaptive:
            rate *= 1.25+.25*(np.arange(n) % 2)
        result.append(rate)
        parent = rate
    return result


def mixture(plan):
    x = np.zeros(len(POLICY))
    for k, v in plan:
        require(0 <= k < len(x) and v >= 0., "mixture support")
        x[k] += v
    require(abs(x.sum()-1.) < 1.e-10, "unit probability")
    return x/x.sum()


def simplex(x):
    v = x.clip(0.)
    require(np.isfinite(v).all() and v.sum() > 0., "distribution")
    return v/v.sum()


def finite(a):
    """Return feasible mixtures for each player. Bounds do not rely on a solver's objective."""
    m, n = a.shape
    if min(m, n) == 1:
        return np.eye(m)[a[:, 0].argmin()], np.eye(n)[a[0].argmax()]
    b = (a-a.min())*min(1.e8, 100./max(np.ptp(a), 1.e-12))
    sol = linprog(np.r_[np.zeros(m), 1.], A_ub=np.column_stack([b.T, -np.ones(n)]),
                  b_ub=np.zeros(n), A_eq=np.array([np.r_[np.ones(m), 0.]]), b_eq=[1.],
                  bounds=[(0., None)]*m+[(None, None)], method="highs-ds",
                  options=dict(primal_feasibility_tolerance=1.e-10, dual_feasibility_tolerance=1.e-10))
    require(sol.success, "restricted game")
    return simplex(sol.x[:-1]), simplex(-sol.ineqlin.marginals)


class Tree:
    def __init__(self, law, history, at, rate):
        require(history.shape == (len(law.w), 4) and np.array_equal(history[:, 1:]//2, history[:, :-1])
                and history.min() >= 0 and history[:, 0].max() < 2 and
                at.shape == (len(law.index), 4) and np.isfinite(at).all() and at.min() > 0., "tree")
        self.law, self.history, self.at, self.rate = law, history, at, rate
        self.path = history[law.parent]
        self.chance, self.ratio, self.stop, self.weight = [], [], [], []
        before = np.ones(1)
        risk = np.array([ETA])
        for t, n in enumerate(WIDTHS):
            mass = np.bincount(history[:, t], law.w, minlength=n)
            require(mass.min() > 0. and rate[t].shape == (n,) and np.isfinite(rate[t]).all() and
                    (rate[t] >= np.repeat(risk, 2)).all(), "observed nondecreasing risk")
            self.chance.append(mass/np.repeat(before, 2))
            self.ratio.append(np.repeat(risk, 2)/rate[t])
            self.weight.append(mass)
            if t < 3:
                done = POLICY[:, np.arange(n) << (2-t)] <= t
                prob = np.where(done, 1., 1./(4-t))
            else:
                prob = np.ones((len(POLICY), n))
            self.stop.append(prob)
            before, risk = mass, rate[t]

    def moments(self, p):
        w = self.law.w[self.law.parent]*p
        return np.concatenate([np.bincount(self.path[:, t], w*self.at[:, t], minlength=n)/self.weight[t]
                               for t, n in enumerate(WIDTHS)])

    def price(self, gradient):
        # Coupling.maximize incorporates the population weights, so leave those to it.
        c = np.zeros(len(self.path))
        for t, idx in enumerate(BLOCK):
            c += self.at[:, t]*(gradient[idx]/self.weight[t])[self.path[:, t]]
        r, prob = self.law.maximize(c)
        y = self.moments(prob)
        require(abs(gradient @ y-r["value"]) < 1.e-10, "linear price")
        return y, r

    def policy(self, moments, menu=None):
        """Root moments and derivatives with respect to all 30 conditional delivery moments."""
        require(moments.shape == (30,) and np.isfinite(moments).all() and moments.min() > 0., "moments")
        ids = slice(None) if menu is None else np.asarray(menu, int)
        derivative = [None]*4
        nxt = 0.
        for t in reversed(range(4)):
            q = self.stop[t][ids]
            m = q*moments[BLOCK[t]]+(1.-q)*nxt
            edge = self.chance[t]*m**self.ratio[t]
            derivative[t] = self.ratio[t]*edge/m
            nxt = edge.reshape(len(m), -1, 2).sum(2)
        adj = np.ones((len(nxt), 1))
        g = []
        for t in range(4):
            a = np.repeat(adj, 2, axis=1)*derivative[t]
            q = self.stop[t][ids]
            g.append(a*q)
            adj = a*(1.-q)
        return nxt[:, 0], np.concatenate(g, 1)

    def best(self, y, restricted, fixed):
        if fixed is not None:
            ids = np.flatnonzero(fixed)
            val, gradient = self.policy(y, ids)
            return float(fixed[ids] @ val), fixed[ids] @ gradient, -1
        ids = CONSTANT if restricted else np.arange(len(POLICY))
        val, gradient = self.policy(y, ids)
        j = int(val.argmin())
        return float(val[j]), gradient[j], int(ids[j])

    def solve(self, restricted=False, plan=None, tolerance=2.e-10):
        """Mixed tangent planes yield a feasible upper bound even if the matrix game is approximate."""
        require(plan is None or not restricted, "domain")
        fixed = None if plan is None else mixture(plan)
        independent = self.moments(self.law.means)
        arg = self.best(independent, restricted, fixed)
        lo = arg[0]
        hi = np.inf
        vertices, planes, basis, trace = [independent], [], [], []
        y = independent
        for _ in range(128):
            v, g, k = self.best(y, restricted, fixed)
            lo = max(lo, v)
            planes.append(np.r_[v-g @ y, g])
            basis.append(k)
            matrix = np.array(planes)
            points = np.array(vertices)
            game = matrix[:, :1]+matrix[:, 1:] @ points.T
            alpha, beta = finite(game)
            y = beta @ points
            current = self.best(y, restricted, fixed)[0]
            lo = max(lo, current)
            coef = alpha @ matrix
            extreme, r = self.price(coef[1:])
            upper = float(coef[0]+r["upper"])
            if upper < hi:
                hi = upper
                x = fixed.copy() if fixed is not None else np.bincount(basis, alpha, minlength=len(POLICY))
            gap = float((alpha @ game).max()-(game @ beta).min())
            trace.append([lo, hi, current, upper, gap, r["gap"], r["error"]])
            require(lo <= hi+1.e-10 and gap < 1.e-8, "full game bounds")
            if hi-lo < tolerance:
                break
            vertices.append(extreme)
        require(hi-lo < 1.e-8, "pricing tolerance")
        support = [[int(k), float(x[k])] for k in np.flatnonzero(x)]
        m = float(x @ self.policy(independent)[0])
        require(m <= hi+1.e-10, "independent law within upper bound")
        return dict(lower=lo, upper=hi, gap=max(0., hi-lo), support=support, independent=m,
                    best_independent=arg[0], choice=arg[2], steps=len(trace), trace=trace,
                    ce=[-float(np.log(hi))/ETA, -float(np.log(lo))/ETA])


def problem(law, history, runs, fee, adaptive):
    """Input arrays contain each seed's constant-risk moments by atom and time, before seed pooling."""
    rate = coefficients(adaptive)
    power = np.column_stack([rate[t][history[law.parent, t]]/ETA for t in range(4)])
    extra = np.exp(np.arange(4)*ETA*fee/256.)
    at = np.mean([(s*extra)**power for s in runs], 0)
    return Tree(law, history, at, rate)
