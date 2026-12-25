"""Exhaustive binary laws, arbitrary ties, positive prices, and a strict mixing example."""
from itertools import product
import numpy as np
from scipy.optimize import linprog
from audience_transport import Coupling
from exit_tree import Exit, POLICY, CONSTANT, propose, voluntary
from resource_opt import require
from test_audience_transport import vertices


def run():
    require(POLICY.shape == (676, 8) and len(np.unique(POLICY, axis=0)) == 676
            and np.array_equal(POLICY[CONSTANT], np.repeat(np.arange(4)[:, None], 8, 1)), "counts")
    histories = np.arange(16)[:, None] >> np.arange(3, -1, -1)
    for i in range(676):
        require(np.array_equal(propose(histories, i), POLICY[i, histories[:, 2]]), "siblings")
    rng = np.random.default_rng(1778)
    n, worst = 0, 0.
    for j in range(10):
        votes = rng.integers(1, 9, (2, 3, 2))
        if not j:
            votes[:] = 1
        w = np.array([.4, .6])
        law = Coupling(votes, w)
        h = histories[[0, j]]
        c = np.exp(.5*rng.normal(size=(16, 4)))
        if not j:
            c[:] = 1.
        fee = (0, 1, 4)[j%3]
        q = Exit(law, h, c, fee)
        z = q.fit()
        known = np.array(list(product(*map(vertices, votes))))
        r = np.einsum("rkx,kxt,k->rkt", known, c.reshape(2, 8, 4), w)
        r *= np.exp(np.arange(4)*fee/1024.)
        table = np.stack([r[:, :, np.minimum(np.arange(4), t)].mean(2) for t in range(4)], 2)
        gain = (table[:, 0, POLICY[:, h[0, 2]]]+table[:, 1, POLICY[:, h[1, 2]]])/r.sum(1).mean(1)[:, None]
        n += len(gain)*len(POLICY)
        pure = gain.max(0)
        for key, exact in [("robust", pure.min()), ("fixed_robust", pure[CONSTANT].min())]:
            v = z[key]
            worst = max(worst, abs(exact-v["upper"]), abs(exact-v["lower"]),
                        abs(exact-pure[v["policy"]]))
        idx = np.unique(gain, axis=1, return_index=True)[1]
        g = gain[:, idx]
        y = linprog(np.r_[np.zeros(len(idx)), 1.], A_ub=np.column_stack([g, -np.ones(len(g))]),
                    b_ub=np.zeros(len(g)), A_eq=np.array([np.r_[np.ones(len(idx)), 0.]]), b_eq=[1.],
                    options=dict(primal_feasibility_tolerance=1.e-10, dual_feasibility_tolerance=1.e-10))
        require(y.success, "reference")
        v = z["mixed"]
        actual = sum(prob*gain[:, k] for k, prob in v["support"])
        worst = max(worst, abs(y.fun-v["upper"]), abs(y.fun-v["lower"]), abs(actual.max()-y.fun))
    # The first and second stops favor opposite joint responses. The reference moment is one.
    law = Coupling(np.ones((1, 3, 2)), np.ones(1))
    alt = np.array([1, 1, -1, -1, -1, -1, 1, 1])*.12
    target = np.stack([.92+alt, .92-alt, np.full(8, 1.01), np.ones(8)], 1)
    c = np.zeros_like(target)
    for t in range(4):
        c[:, t] = (4*target[:, t]-c[:, :t].sum(1))/(4-t)
    require(c.min() > 0. and abs(voluntary(c)-target).max() < 1.e-12, "moment construction")
    test = Exit(law, histories[:1], c, 0).fit()
    require(abs(test["robust"]["lower"]-1.) < 1.e-11 and
            abs(test["mixed"]["upper"]-.92) < 1.e-11, "randomization is material")
    require(worst < 1.e-9, "independent enumeration")
    print(n, worst, test["mixed"]["support"])


if __name__ == "__main__":
    run()
