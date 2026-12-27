"""Independent atom values, envelope slopes, causal calendars and full MILP vs decomposed bounds."""
import numpy as np

from audience_utility import SPANS, project, rates
from dates_opt import FEES
from debit import UNIT, PRICES
from rebalance_domain import MODES
from rebalance_master import Master
from rebalance_price import Market, ROUTES, probability, transform, inverse
from resource_opt import require


def example(rng):
    k, seeds = 32, 3
    return dict(history=np.tile(ROUTES, (2, 1)), y=project(rng.random((k, 378))),
        prior=project(rng.random((k, 378))), c=project(rng.random((k*seeds*4, 378))).reshape(k, seeds, 4, 378),
        q=rng.integers(0, UNIT//11, (k, seeds, 4, 4)), w=np.full(k, 1./k),
        scale=np.array([.5, .2, .15]), votes=rng.integers(0, 3, (k, 3, 6))+np.eye(6, dtype=int)[0])


def direct(data, market, table):
    out, cost = [], []
    z = table[market.leaf]
    for s in range(3):
        a = z[:, :, :4]+z[:, :, 4:5]*(data["q"][:, s]/UNIT)
        results = []
        current = data["prior"].copy()
        for j in range(4):
            for head, (l, r) in enumerate(SPANS):
                current[:, l:r] += a[:, j, head:head+1]*(data["c"][:, s, j, l:r]-data["prior"][:, l:r])
            results.append(current.copy())
        out.append(np.stack(results, 1))
        cost.append(np.cumsum(a @ PRICES/16.+z[:, :, 5]*np.array([0., .25, .25, .5]), 1)/256.)
    parent = market.law.parent
    draft = np.stack(out, 1)[parent]
    truth = data["y"][parent].copy()
    for m, bits in enumerate(np.unravel_index(market.law.index % 216, (6, 6, 6))):
        r = SPANS[m+1][1]
        truth[:, r-6:r] = np.eye(6)[bits]
    err = (draft-truth[:, None, None])**2*rates(data["scale"])
    loss = np.stack([err[..., l:r].sum(3) for l, r in SPANS], 3)
    return 1.-loss.sum(3)/8.-loss.max(3)/2.-np.stack(cost, 1)[parent]


def run():
    rng = np.random.default_rng(4518)
    data = example(rng)
    err = np.zeros(7)
    for neutralize in (False, True):
        m = Market(data, neutralize)
        table = rng.uniform(.02, .1, size=(16, 4, 6))
        table[:, :, 4:] *= 5.
        v, y = m.value(table, False)
        err[0] = max(err[0], abs(direct(data, m, table)-y).max())
        err[1] = max(err[1], abs(transform(y, m.at).mean((1, 2))-v).max())
        r, slope, bound, law = m.value(table)
        err[2] = max(err[2], abs(m.law.expected(v, law)-r.sum()))
        for trial in range(8):
            direction = rng.standard_normal(table.shape)
            def val(t):
                return m.law.expected(m.value(table+t*direction, False)[0], law)
            h = 1.e-6
            err[3] = max(err[3], abs((val(h)-val(-h))/(2.*h)-(direction*slope).sum()))
            step = .01
            err[4] = max(err[4], val(0.)+step*(direction*slope).sum()-val(step))
        err[5] = max(err[5], abs(inverse(transform(.436, m.mean), m.mean)-.436))
    for mode in MODES:
        master = Master(mode)
        d = master.domain
        x = d.original(1)
        for step in range(5):
            actions = d.validate(x)
            v, grad, bound, law = m.value(actions)
            master.cut(x, v, grad)
            master.candidate(x, v, bound["gap"])
            before = x
            x, low, upper, _ = master.price()
            other, lb, _ = d.price(master.slopes, master.intercepts, master.reference)
            d.validate(other)
            err[6] = max(err[6], abs(lb-low))
            require(low <= upper+1.e-10, "weak duality")
            for j in range(3):
                for prefix in np.unique(ROUTES[:, j]):
                    block = actions[ROUTES[:, j] == prefix]
                    require(np.ptp(block[:, j], axis=0).max() < 1.e-10 and
                            np.ptp(block[:, j+1, 5]) < 1.e-10, "causality")
    require(err.max() < 2.e-8, "agreement")
    print(err)


if __name__ == "__main__":
    run()
