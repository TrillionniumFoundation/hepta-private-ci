"""A non-CARA recursive utility. Ascending absolute risk permits a concave perspective game."""
import numpy as np
from av_opt import ETA
from clock_game import Calendar
from exit_tree import POLICY
from nested_game import BLOCK, WIDTHS, Tree, coefficients
from resource_opt import require

CURVES = (1.5, 3.)


def pivot(rate, steep):
    """Set absolute risk at .5 to the prescribed rate."""
    require(np.min(rate) > 0. and np.max(rate) < steep, "risk range")
    return .5+np.log(steep/rate-1.)/steep


def transform(y, b, steep):
    return np.logaddexp(0., steep*(b-y))/steep


def inverse(m, b, steep):
    require(np.min(m) > 0., "positive moment")
    return b-m-np.log(-np.expm1(-steep*m))/steep


def edge(m, bh, bj, steep):
    """Parent transform of child inverse, plus derivative with respect to the child moment."""
    c = np.exp(steep*(bh-bj))
    require(np.min(c) >= 1.-1.e-12, "ordered risk")
    delta = (c-1.)*(-np.expm1(-steep*m))
    return m+np.log1p(delta)/steep, c/(1.+delta)


class Level(Calendar):
    def __init__(self, law, history, runs, person, steep, shift=0., adaptive=True, radius=0.):
        # Use the same filtration, linear pricing and terminal mass estimates as Calendar.
        super().__init__(law, history, [np.ones_like(runs[0])], person, True, radius, adaptive)
        self.steep = steep
        self.root = float(pivot(ETA, steep))
        self.pivots = [pivot(r, steep) for r in coefficients(adaptive)]
        self.load.clear()
        require(all(z.shape == (len(law.index), 4) and np.isfinite(z).all() and z.min() > 0.
                    for z in runs), "constant-risk input moments")
        raw = [-np.log(z)/ETA+shift for z in runs]
        for t in range(4):
            b = self.pivots[t][self.path[:, t]]
            for s in range(t+1):
                z = np.mean([transform(y[:, s], b, steep) for y in raw], 0)
                require(z.min() > 0. and np.isfinite(z).all(), "moment domain")
                self.load.append((t, s+1, z))

    def policy(self, y, menu=None):
        table = y.reshape(5, 30)
        idx = np.arange(len(POLICY)) if menu is None else np.asarray(menu, int)
        next_value = 0.
        cache = [None]*4
        for t in reversed(range(4)):
            slot = np.arange(WIDTHS[t])+BLOCK[t].start
            mass = table[0, slot]
            term = table[1+self.orders[t][idx], slot]
            q = self.hazard[t][idx]
            u = q*term+(1.-q)*next_value
            m = np.divide(u, mass, out=np.ones_like(u), where=mass > 0.)
            parent = self.root if not t else np.repeat(self.pivots[t-1], 2)
            v, derivative = edge(m, parent, self.pivots[t], self.steep)
            require(m.min() > 0. and mass.min() >= 0. and np.isfinite(v).all(), "moments")
            cache[t] = (derivative, v-m*derivative)
            next_value = (mass*v).reshape(len(idx), -1, 2).sum(2)
        g = np.zeros((len(idx), 5, 30))
        row = np.arange(len(idx))[:, None]
        adj = np.ones_like(next_value)
        for t, n in enumerate(WIDTHS):
            d, h = cache[t]
            a = np.repeat(adj, 2, 1)
            g[:, 0, BLOCK[t]] = a*h
            q = self.hazard[t][idx]
            g[row, 1+self.orders[t][idx], np.arange(n)+BLOCK[t].start] = a*d*q
            adj = a*d*(1.-q)
        return next_value[:, 0], g.reshape(len(idx), -1)

    def certainty(self, x):
        return float(inverse(x, self.root, self.steep))

    def solve(self, restricted=False, plan=None, tolerance=2.e-10):
        v = Tree.solve(self, restricted, plan, tolerance)
        # Optimization is on moments only. Report in the root transform's actual score units.
        v["ce"] = [self.certainty(v["upper"]), self.certainty(v["lower"])]
        v["known"] = self.certainty(v["independent"])
        return v
