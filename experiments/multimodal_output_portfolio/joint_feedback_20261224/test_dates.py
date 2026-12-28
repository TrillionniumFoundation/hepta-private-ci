"""Independent scalar recursion, direct Gram expansion and checks on all table families."""
import numpy as np

from dates_data import SIG
from dates_opt import Allocation, choices, FEES
from av_opt import downside
from resource_opt import C, require


def synthetic(n, rng):
    g = rng.normal(size=(n, 4, 5, 9))
    data = dict(q=g @ g.transpose(0, 1, 3, 2)/24., w=rng.dirichlet(np.full(n, 2.)))
    for key in SIG:
        h = rng.integers(0, 16, n)
        data[key] = h[:, None]//np.array([8, 4, 2, 1])
    return data


def by_hand(data, y, i, pref, selected):
    w = data["w"]
    mass = w[selected].sum()
    groups = {}
    for ix in selected:
        key = tuple(data[k][ix, i] for k in SIG)
        groups.setdefault(key, []).append(ix)
    probs, values = [], []
    for key, members in groups.items():
        ids = np.array(members)
        pu = w[ids].sum()
        probs.append(pu/mass)
        fresh = (pref+key[0]%2)/2.
        strength = .08+.24*fresh
        term = downside(w[ids]/pu, y[ids, i], strength)[0]
        if i < 3:
            later = by_hand(data, y, i+1, fresh, ids)
            h = 1./(4-i)
            term = downside(np.array([h, 1-h]), np.array([term, later]), strength)[0]
        values.append(term)
    return downside(np.array(probs), np.array(values), .08+.24*pref)[0]


def check():
    rng = np.random.default_rng(329041)
    data = synthetic(83, rng)
    errs = np.zeros(4)
    n = 0
    for _, spec in choices():
        p = Allocation(data, *spec)
        x = p.project(rng.uniform(.03, .14, p.d))
        v, w, q, g, a, net, _ = p.value(x)
        if p.risk == "forward":
            ref = by_hand(data, net, 0, .5, np.arange(p.n))
            errs[0] = max(errs[0], abs(v-ref))
        actions = p.increments(x)
        if p.mode == "wait":
            require(not actions[:, :3].any(), "deferred")
        for i in range(4):
            amt = actions.copy()
            amt[:, i+1:] = 0.
            z = np.concatenate([amt.transpose(0, 2, 1), np.ones((p.n, 4, 1))], 2)
            direct = 1.-np.einsum("nmi,nmij,nmj->nm", z, data["q"], z)
            errs[1] = max(errs[1], abs(direct-q.reshape(p.n, 4, 4)[:, i]).max())
            cost = amt.sum(1) @ C
            exact = direct.sum(1)/8 + direct.min(1)/2.-(FEES[i]+cost/16.)/256.
            errs[2] = max(errs[2], abs(exact-net[:, i]).max())
            require(cost.max() <= 15.+1.e-10 and amt.sum(1).max() <= 1.+1.e-10, "budget")
        tau = .015
        direction = rng.normal(size=p.d)*p.upper
        eps = 2.e-7
        dv = p.objective(x, tau)[1] @ direction
        fd = sum(j*p.objective(x+j*eps*direction, tau)[0] for j in (-1., 1.))/(2*eps)
        errs[3] = max(errs[3], abs(fd-dv))
        limit = p.bound(x, tau)
        for _ in range(5):
            z = p.project(rng.uniform(0., .5, p.d))
            require(p.value(z)[0] <= limit["value"]+limit["gap"]+1.e-10, "support")
        n += 1
    require(n == 104 and errs[:3].max() < 1.e-12 and errs[-1] < 5.e-6, "checks")
    print(n, errs)


if __name__ == "__main__":
    check()
