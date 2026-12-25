"""Independent games, actual nested repricing and universal pointwise inequalities."""
from tree_safe import (np, torch, K, BASE, Law, GRID, paired_solve, reprice, require, text_upper,
                       bounds, penalty, lower, utility, transform_delta, indices, itertools,
                       MODELS, ALPHA, WIDTH, CENTER)
from tree_risk import Tree
from tree_policy import inverse


def adversary(law, y, rho, law_sample):
    # Draw a conditional law of payment and child, without decoupling them.
    old = None
    for t in reversed(range(4)):
        g = law.tree.raw[t]
        v = []
        for j, weights in enumerate(law_sample[t]):
            at = np.flatnonzero(g == j)
            b = law.beta[t][j]
            amount = utility(y[at, t], b)
            if old is not None:
                amount += (3-t)*utility(old[at], b)
            adj = rho*weights+(1.-rho)/len(weights)
            v.append(inverse((adj@amount)/(4.-t), b))
        old = np.asarray(v)[g]
    return utility(np.asarray(v), BASE)@(rho*law_sample[4]+(1.-rho)*law.root)


def games(rng):
    bits = np.array([[0, 1, 0, 0], [0, 1, 0, 1], [0, 1, 0, 1],
                     [0, 1, 1, 0], [0, 1, 1, 1]], np.float32)
    law = Law(Tree(bits[..., None], bits, "cpu"))
    x = rng.uniform(-1.1, .3, size=(5, 4))
    y = np.zeros((K, 5, 4))
    for t in range(4):
        y[:, :, t] = x[:, t]
        for j in range(min(t+1, 3)):
            y[:, :, t] += rng.uniform(-.1, .1, size=(5, 5))[GRID[:, j]]
    delta = transform_delta(y, law)
    day = []
    for t in range(4):
        d = delta[::K//min(K, 5**(t+1)), :, t]
        a = np.ones((len(d), len(law.size[t])), bool)
        if t == 2:
            a[:, 1] = (GRID[:, 2] <= GRID[:, 0]+1)
        pair = np.stack([d[:, g == k].min(-1) for g in [law.tree.raw[min(3, t+1)]] for k in np.unique(g)], 1)
        ext = np.stack([d[:, g == k].min(-1) for g in [law.tree.raw[t]] for k in np.unique(g)], 1)
        day.append((a, law.means(d, t), pair, ext))
    modes = [("empirical", .25), ("unknown", .25)]
    trials = paired_solve(law, day, modes)
    feasible = [[ [a], [b], [c, d] ] for a, b, c, d in itertools.product(range(5), repeat=4) if d <= a+1]
    for result in trials:
        p = result["choices"]
        kind, rho = result["kind"], result["rho"]
        optimum = max(reprice(law, day, x, kind, rho) for x in feasible)
        require(p in feasible and abs(result["lower"]-optimum) < 1.e-12, "all policies")
        ix = indices(p, law)
        deployed = y[ix[law.leaf], np.arange(law.n)]
        for _ in range(50):
            w = [[rng.dirichlet(np.ones(j)) for j in a] for a in law.size]+[np.ones(1)]
            actual = adversary(law, deployed, rho, w)-adversary(law, y[-1], rho, w)
            require(actual+1.e-12 >= optimum, "bound")
        print("policies", kind, len(feasible), optimum)
    require(trials[1]["lower"] <= trials[0]["lower"]+1.e-12, "decoupling")


def losses(rng):
    k, n = 16, 77
    s = np.array([.15, .45, .75])
    a, b = rng.choice(s, (2, k, n, 4))
    x, y = 1.-rng.lognormal(size=(2, k, n, 4))
    true = utility(x, a)-utility(y, a)
    require((lower(utility(x, b)-utility(y, b), a, b) <= true+1.e-12).all(), "secant")
    q = rng.dirichlet([.5]*5, size=(k, n, 4))[..., :4].swapaxes(-1, -2)
    q0 = q[-1:]
    r = rng.uniform(0., 4001., size=(k, n, 4))
    o, z = [1.+np.cumsum(ALPHA*v[..., 0]*(r-1.), -1) for v in (q0, q)]
    require((text_upper(q[..., 0], q0[..., 0])+1.e-12 >= np.log(o/z)).all(), "text")
    target = rng.uniform(size=(n, 1, 3))
    init = np.array([.4, .6, .01])
    scale = np.array([6., .05, .1, .000003])
    delta = rng.uniform(size=(n, 4, 3))-init
    def value(book, prob):
        position = init+np.cumsum(np.broadcast_to(book, q.shape)[..., 1:]*delta, -2)
        err = np.concatenate((-np.log(prob[..., None]/4001.), (position-target)**2), -1)/scale
        return utility(1.-err.sum(-1)/8.-err.max(-1)/2., b)
    d = value(q, z)-value(q0, o)
    low = penalty(q, q0, delta, init, scale, b)
    require((d+1.e-9 >= low).all() and (low[-1] == 0.).all(), "head extrema")
    print("pointwise", low.size)


if __name__ == "__main__":
    rng = np.random.default_rng(49107)
    games(rng)
    losses(rng)
