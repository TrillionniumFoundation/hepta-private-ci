"""Perspective recursion with uncertain participant weights and separate delivery and scoring dates."""
import numpy as np
from av_opt import ETA
from exit_tree import POLICY
from nested_game import BLOCK, WIDTHS, Tree, coefficients
from resource_opt import require


def tilt(values, radius):
    """Multipliers for a symmetric box on an equally weighted population. Support ties are harmless."""
    require(len(values) > 0 and 0. <= radius < 1., "weight radius")
    multipliers = np.ones(len(values))
    half = len(values)//2
    if half and radius:
        idx = np.argsort(values, kind="stable")
        multipliers[idx[:half]] -= radius
        multipliers[idx[-half:]] += radius
    return multipliers


class Calendar:
    """Share the finite adversary algorithm, retaining mass rather than conditional probabilities."""
    best = Tree.best
    solve = Tree.solve

    def __init__(self, law, history, runs, person, deferred, radius=0., adaptive=True):
        groups, self.actor = np.unique(person, return_inverse=True)
        weights = np.bincount(self.actor, law.w)
        require(history.shape == (len(law.w), 4) and len(self.actor) == len(law.w)
                and np.array_equal(history[:, 1:]//2, history[:, :-1]) and history[:, 0].min() >= 0
                and history[:, 0].max() < 2 and abs(weights-1./len(groups)).max() < 1.e-10
                and 0 <= radius < 1 and type(deferred) is bool, "nominal panel")
        self.law, self.radius, self.deferred = law, radius, deferred
        self.path = history[law.parent]
        rate = coefficients(adaptive)
        require(all(x.shape == (len(law.index), 4) and np.isfinite(x).all() and x.min() > 0.
                    for x in runs), "atom prices")
        self.orders, self.hazard, self.ratio = [], [], []
        self.load = []
        previous = np.array([ETA])
        for t, n in enumerate(WIDTHS):
            self.ratio.append(np.repeat(previous, 2)/rate[t])
            previous = rate[t]
            history_node = np.arange(n) << (2-t) if t < 3 else np.arange(n)//2
            end = POLICY[:, history_node]
            dates = np.minimum(t, end) if deferred else np.full_like(end, t)
            q = np.full(end.shape, 1./(4-t)) if deferred else np.where(end <= t, 1., 1./(4-t))
            self.orders.append(dates)
            self.hazard.append(q)
            power = rate[t][self.path[:, t]]/ETA
            for s in (range(t+1) if deferred else (t,)):
                z = np.mean([x[:, s]**power for x in runs], 0)
                self.load.append((t, s+1, z))

    def moments(self, p):
        """p is each conditional coupling times its performer's multiplier relative to nominal mass."""
        w = p*self.law.w[self.law.parent]
        result = np.zeros((5, 30))
        for t, n in enumerate(WIDTHS):
            result[0, BLOCK[t]] = np.bincount(self.path[:, t], w, minlength=n)
        for t, j, z in self.load:
            result[j, BLOCK[t]] = np.bincount(self.path[:, t], w*z, minlength=WIDTHS[t])
        return result.ravel()

    def policy(self, y, menu=None):
        table = y.reshape(5, 30)
        idx = np.arange(len(POLICY)) if menu is None else np.asarray(menu, int)
        val = 0.
        cache = [None]*4
        for t in reversed(range(4)):
            slot = np.arange(WIDTHS[t])+BLOCK[t].start
            m = table[0, slot]
            term = table[1+self.orders[t][idx], slot]
            q = self.hazard[t][idx]
            u = q*term+(1.-q)*val
            # Empty histories stay empty at all feasible weights on this panel.
            conditional = np.divide(u, m, out=np.ones_like(u), where=m > 0.)
            r = self.ratio[t]
            v = conditional**r
            require(np.isfinite(v).all() and v.min() > 0 and m.min() >= 0., "root transform")
            cache[t] = (r*v/conditional, (1.-r)*v)
            val = (m*v).reshape(len(idx), -1, 2).sum(2)
        g = np.zeros((len(idx), 5, 30))
        row = np.arange(len(idx))[:, None]
        adj = np.ones_like(val)
        for t, n in enumerate(WIDTHS):
            z, mass = cache[t]
            a = np.repeat(adj, 2, 1)
            g[:, 0, BLOCK[t]] = a*mass
            back = a*z
            q = self.hazard[t][idx]
            g[row, 1+self.orders[t][idx], np.arange(n)+BLOCK[t].start] = q*back
            adj = (1.-q)*back
        return val[:, 0], g.reshape(len(idx), -1)

    def price(self, gradient):
        g = gradient.reshape(5, 30)
        c = np.zeros(len(self.path))
        for t in range(4):
            c += g[0, BLOCK[t]][self.path[:, t]]
        for t, j, z in self.load:
            c += z*g[j, BLOCK[t]][self.path[:, t]]
        row, p = self.law.maximize(c)
        record = np.add.reduceat(p*c, self.law.origin)
        scores = np.bincount(self.actor, record*self.law.w)
        density = tilt(scores, self.radius)
        x = self.moments(p*density[self.actor[self.law.parent]])
        score = float(density @ scores)
        residual = (1.+self.radius)*row["gap"]
        require(abs(float(x @ gradient)-score) < 1.e-10 and abs(density.mean()-1.) < 1.e-10,
                "perspective support")
        return x, dict(value=score, upper=score+residual, gap=residual, error=row["error"])
