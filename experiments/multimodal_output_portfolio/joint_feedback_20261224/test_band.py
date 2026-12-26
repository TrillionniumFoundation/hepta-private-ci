"""Cover all rules at endpoints and interior points of a common coupling segment."""
import numpy as np
from exit_tree import POLICY
from nested_band import Band, combine
from nested_game import coefficients, mixture
from resource_opt import require
from test_nested import tiny


def validate():
    rng = np.random.default_rng(791204)
    q, law = tiny(True)
    tree = q()
    checks = 0
    for mode in range(3):
        rate = coefficients(mode > 0)
        if mode == 2:
            rate[1] *= .4
            rate[3] *= .65
        at = rng.uniform(.65, 1.25, size=tree.at.shape)
        b = Band(tree.law, tree.history, [at], 1, rate)
        ids = np.arange(len(POLICY))
        y = b.tree.moments(law(.28))
        low, high = [combine(b.tree, rate, b.box, y, ids, k) for k in (-1, 1)]
        plans = ([[27, .25], [413, .75]], [[675, 1.]])
        interval = b.compare(*plans)
        for t in np.linspace(0., 1., 49):
            x = b.tree.moments(law(t))
            z = np.r_[1., x]
            value = combine(b.tree, rate, b.box, x, ids, 0)
            if mode < 2:
                # Build a separate implementation using nondecreasing-risk edge transformations.
                from nested_game import Tree
                sample = Tree(tree.law, tree.history, b.tree.at, rate)
                require(np.max(abs(value-sample.policy(x)[0])) < 1.e-11, "monotone case")
            require((low @ z-value).max() < 1.e-11 and (value-high @ z).max() < 1.e-11, "all policies")
            a, c = [mixture(u) @ value for u in plans]
            contrast = 4.*np.log(c/a)
            require(interval["lower"]-1.e-10 <= contrast <= interval["upper"]+1.e-10, "difference")
            checks += len(ids)
    print(checks)


if __name__ == "__main__":
    validate()
