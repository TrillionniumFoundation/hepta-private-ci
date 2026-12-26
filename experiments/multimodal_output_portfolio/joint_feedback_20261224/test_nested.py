"""Roll out all 676 rules directly, then solve a shared one-dimensional family independently."""
import numpy as np
from scipy.optimize import minimize_scalar
from audience_transport import Coupling
from av_opt import ETA
from exit_tree import POLICY, CONSTANT, propose, voluntary
from nested_game import BLOCK, Tree, coefficients, mixture
from resource_opt import require


def tiny(adaptive):
    v = np.zeros((16, 3, 2))
    v[:, :, 0] = 1.
    v[0, :2, 1] = 1.
    law = Coupling(v, np.full(16, 1./16.))
    history = np.arange(16)[:, None] >> np.arange(3, -1, -1)
    rng = np.random.default_rng(9116)
    at = rng.uniform(.66, 1.1, (len(law.index), 4))
    at[:4] = .95
    rate = coefficients(adaptive)
    def model():
        return Tree(law, history, at, rate)
    def prob(t):
        return np.r_[np.array([t, 1.-t, 1.-t, t])*.5, np.ones(15)]
    return model, prob


def reference(tree, y, k):
    def val(t, j):
        a = y[BLOCK[t]][j]
        eta = tree.rate[t][j]
        if t == 3 or POLICY[k, j << (2-t)] == t:
            return -np.log(a)/eta
        follow = sum(tree.chance[t+1][l]*np.exp(-eta*val(t+1, l)) for l in (2*j, 2*j+1))
        return -np.log((a+(3-t)*follow)/(4-t))/eta
    return sum(tree.chance[0][j]*np.exp(-ETA*val(0, j)) for j in (0, 1))


def validate():
    rng = np.random.default_rng(523407)
    worst = np.zeros(5)
    for changing in (False, True):
        factory, prob = tiny(changing)
        q = factory()
        for i in range(7):
            q.at[:4] = rng.uniform(.45, 1.4, (4, 4))
            if i == 0:
                q.at[:] = 1.
                q.at[:4] = np.array([[1.22, .62, 1.15, 1.15], [.62, 1.22, 1.15, 1.15],
                                     [.62, 1.22, 1.15, 1.15], [1.22, .62, 1.15, 1.15]])
            y = q.moments(prob(.33))
            v, g = q.policy(y)
            exact = np.array([reference(q, y, j) for j in range(len(v))])
            worst[0] = max(worst[0], abs(exact-v).max())
            d = rng.normal(size=len(y))
            diff = (q.policy(y+1.e-5*d)[0]-q.policy(y-1.e-5*d)[0])/2.e-5
            worst[1] = max(worst[1], abs(diff-g @ d).max())
            for t in (0., .2, .5, 1.):
                z = q.moments(prob(t))
                require((q.policy(z)[0]-v-g @ (z-y)).max() <= 1.e-10, "concave tangent")
            if not changing:
                a = voluntary(q.at)
                for j, theory in enumerate(v):
                    stop = propose(q.history, j)
                    full = a[np.arange(len(a)), stop[q.law.parent]]
                    worst[2] = max(worst[2], abs(q.law.expected(full, prob(.33))-theory))
            for restricted in (True, False):
                fit = q.solve(restricted)
                a = mixture(fit["support"])
                def opt(t):
                    scores = q.policy(q.moments(prob(t)))[0]
                    return -float(scores[CONSTANT].min() if restricted else scores.min())
                def one(t):
                    return -float(a @ q.policy(q.moments(prob(t)))[0])
                def maximize(f):
                    return -min(f(0.), f(1.), minimize_scalar(f, bounds=(0., 1.), method="bounded",
                                options=dict(xatol=1.e-13)).fun)
                r, u = maximize(opt), maximize(one)
                worst[3] = max(worst[3], abs(r-fit["upper"]), abs(r-fit["lower"]))
                worst[4] = max(worst[4], abs(u-fit["upper"]))
                require(r <= fit["upper"]+1.e-9 and u >= r-1.e-9 and u <= fit["upper"]+1.e-9,
                        "saddle bound")
                if not i:
                    require(len(fit["support"]) >= 2, "a nontrivial mixture")
    require(worst.max() < 1.e-8, "oracle comparison")
    # A risk decline yields an exponent of two. A tangent at 1 fails to upper-bound the square.
    require(1.5**2 > 1.+2.*.5, "counterexample")
    q = tiny(True)[0]()
    bad = coefficients(True)
    bad[1][0] = .125
    try:
        Tree(q.law, q.history, q.at, bad)
    except ValueError:
        print(worst)
        return
    raise ValueError("admitted decreasing risk")


if __name__ == "__main__":
    validate()
