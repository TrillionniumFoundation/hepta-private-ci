"""Public, deterministic numerical checks without media or neural network imports."""
import numpy as np
from av_opt import Portfolio, Tree, cases, downside
from av_data import simplex, distance, gram, weights, experts
from downside import Driver, Downside
from resource_opt import C, require


def fixture(rng, n):
    p = rng.dirichlet(np.full(n, 5.))
    keys = ("raw", "phase", "hx", "distance")
    h = {k: rng.permutation(np.arange(n) % 4) for k in keys}
    x = rng.normal(size=(n, 4, 3, 4))
    return dict(w=p, q=x @ x.transpose(0, 1, 3, 2)/12., **h)


def check():
    rng = np.random.default_rng(138492)
    checks = 0
    for n in (2, 5, 12, 25, 33):
        p = rng.dirichlet(np.full(n, 2.))
        x = rng.normal(size=n)
        v, g = Driver(p).solve(x, .2)
        a, d = downside(p, x, .2)
        np.testing.assert_allclose(np.r_[v, g], np.r_[a, d], atol=1.e-12, rtol=0)
        checks += 1
    data = fixture(rng, 72)
    q, w, g = (data[k] for k in ("q", "w", "raw"))
    y = rng.normal(size=len(q))
    v, j = Downside(q, w, g//2, g, "feedback", 15., "forward", 1./16).aggregate(y)
    a, b = Tree(w, g).value(y, "forward")
    np.testing.assert_allclose(np.r_[v, j], np.r_[a, b], atol=1.e-12, rtol=0)
    checks += 1
    errors, gaps = [], []
    for name, spec in cases():
        p = Portfolio(data, *spec)
        x = p.project(rng.uniform(.05, .16, p.d))
        t = rng.normal(size=p.d)*p.upper
        tau = .01
        grad = p.objective(x, tau)[1]
        eps = 1.e-6
        diff = sum(s*p.objective(x+s*eps*t, tau)[0] for s in (-1., 1.))/(2*eps)
        errors.append(abs(diff-grad @ t))
        require(errors[-1] < 5.e-6, "directional derivative")
        bound = p.bound(x, tau)
        for _ in range(6):
            z = p.project(rng.uniform(0., .5, p.d))
            require(p.value(z)[0] <= bound["value"] + bound["gap"] + 1.e-10, "global support")
            checks += 1
        res = p.fit()
        gaps.append(res["gap"])
        v = np.array(res["x"])
        a, b = v[p.index].transpose(2, 0, 1)
        z = np.stack([a, b, np.ones_like(b)], -1)
        direct = 1.-np.einsum("nki,nkij,nkj->nk", z, q, z)
        np.testing.assert_allclose(direct, p.value(v)[2], rtol=0, atol=1.e-12)
        require(((a+b) @ C).max() <= 15.+1.e-12 and (a+b).max() <= 1.+1.e-12 and
                v.min() >= 0 and (v <= p.upper).all() and res["gap"] < 1.e-5, name)
        checks += 3
    x = rng.uniform(size=(84, 8, 111))
    y = rng.uniform(size=(84, 171))
    y[:, :27] = simplex(y[:, :27])
    u = rng.uniform(size=(12, 8, 111))
    w = weights(np.repeat(np.arange(7), 12))
    p = experts(w, x, y, u)
    u[:, 4:] += 10
    r = experts(w, x, y, u)
    np.testing.assert_array_equal(p[:, :2], r[:, :2])
    require(abs(p[:, 2]-r[:, 2]).max() > 1.e-4, "late sensitivity")
    gram1, gram2 = gram(p, y[:12]), gram(p, y[12:24])
    np.testing.assert_array_equal(distance(gram1[:, :, :2, :2]), distance(gram2[:, :, :2, :2]))
    checks += 3
    print(dict(checks=checks, max_derivative_error=max(errors), max_gap=max(gaps)))


if __name__ == "__main__":
    check()
