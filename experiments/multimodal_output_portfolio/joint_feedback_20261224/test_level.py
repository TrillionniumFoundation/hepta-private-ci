"""Independent recursion on a finite conditional law and a cash-shift reversal."""
import numpy as np
from scipy.special import expit
from audience_transport import Coupling
from av_opt import ETA
from exit_tree import POLICY, propose, voluntary
from level_game import CURVES, Level, edge, pivot, transform, inverse
from nested_game import coefficients
from resource_opt import require


def direct(level, y, k):
    table = y.reshape(5, 30)
    def step(t, j):
        i = 2**(t+1)-2+j
        mass = table[0, i]
        location = level.pivots[t][j]
        first = POLICY[k, j << (2-t)] if t < 3 else POLICY[k, j//2]
        moment = table[1+min(t, first), i]/mass
        if t < 3:
            z = [step(t+1, c) for c in (2*j, 2*j+1)]
            moment = (moment+(3-t)*sum(p*transform(r, location, level.steep) for r, p in z)/mass)/(4-t)
        return inverse(moment, location, level.steep), mass
    return sum(p*transform(r, level.root, level.steep) for r, p in (step(0, 0), step(0, 1)))


def run():
    rng = np.random.default_rng(51027)
    person = np.repeat(np.arange(4), 4)
    history = np.arange(16)[:, None] >> np.arange(3, -1, -1)
    law = Coupling(rng.integers(1, 10, size=(16, 3, 2)), np.full(16, 1./16.))
    raw = rng.uniform(-1., 1., (len(law.index), 4))
    runs = [np.exp(-ETA*raw)]
    err = np.zeros(8)
    for s in CURVES:
        a = pivot(ETA, s)
        r = np.linspace(-5000., 1., 256)
        err[0] = max(err[0], abs(inverse(transform(r, a, s), a, s)-r).max())
        for rate in coefficients(True):
            b = pivot(rate, s)
            err[1] = max(err[1], abs(s*expit(s*(.5-b))-rate).max())
            m = rng.uniform(.2, 1.2, size=len(b))
            z, g = edge(m, a, b, s)
            err[2] = max(err[2], abs(z-transform(inverse(m, b, s), a, s)).max())
            for trial in rng.uniform(.01, 4., size=(32, len(b))):
                require((edge(trial, a, b, s)[0]-z-g*(trial-m)).max() < 1.e-11, "tangent")
        for adaptive in (True, False):
            q = Level(law, history, runs, person, s, adaptive=adaptive, radius=.5)
            y = q.moments(law.means)
            v, g = q.policy(y)
            for k in rng.choice(len(POLICY), 48, replace=False):
                err[3] = max(err[3], abs(v[k]-direct(q, y, k)))
                if not adaptive:
                    stop = propose(history, k)
                    rows = voluntary(transform(raw, a, s))[np.arange(len(raw)), stop[law.parent]]
                    err[4] = max(err[4], abs(law.expected(rows)-v[k]))
            d = rng.normal(size=len(y))*.01
            diff = (q.policy(y+1.e-5*d)[0]-q.policy(y-1.e-5*d)[0])/2.e-5
            err[5] = max(err[5], abs(diff-g @ d).max())
            err[6] = max(err[6], abs(g @ y-v).max())
            point, _ = q.price(g.mean(0))
            err[7] = max(err[7], (q.policy(point)[0]-g @ point).max())
    # For a softplus generator with increasing absolute risk aversion the same shift can reverse choices.
    a = pivot(ETA, 1.5)
    def difference(shift):
        risky = transform(np.array([0., 1.])+shift, a, 1.5).mean()
        return inverse(risky, a, 1.5)-(.46+shift)
    require(difference(0.) > 0. and difference(.5) < 0., "preference reversal")
    require(err.max() < 1.e-8, "independent references")
    print(err, difference(0.), difference(.5))


if __name__ == "__main__":
    run()
