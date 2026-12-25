"""Verify the extreme prefix, full retention, changed receipts and tangents on all 72 problems."""
import numpy as np
from scipy.optimize import linprog
from after_opt import After, tasks
from bank_opt import deliver
from reserve_price import expose
from resource_opt import C, require
from test_bank import example


def verify():
    data, p, y, offers, scale = example(48)
    data.update(prior=p, y=y, offers=offers, scale=scale, ids=np.arange(len(y)) % 8)
    rng = np.random.default_rng(8211)
    shadow = rng.uniform(.01, .9, (len(y), 4, 2, 4))
    shadow[0, 1:] = 0.
    shadow[0, 0] = [0., 0., 0., 15./16.]
    worst = np.zeros(5)
    total = 0
    for key, spec in tasks():
        k = spec[0]
        base = shadow.copy()
        if spec[1] == "script":
            base[:, :, :, 0] = 0.
        a = np.maximum(1., np.maximum(base.sum(1).max(2), (base.sum(1) @ C)/15.))
        data["shadow"] = base/a[:, None, :, None]
        prob = After(data, *spec)
        x = prob.project(rng.uniform(.01, .4, prob.d))
        amt = prob.increments(x)
        actual = prob.increments(x, integer=True)
        require(prob.scale_by[0].max() == 0., "no remaining funds")
        old = prob.increments(prob.hold)
        require(np.array_equal(amt[:, :k], old[:, :k]) and
                np.array_equal(actual[:, :k], old[:, :k]), "irrevocable")
        require(np.array_equal(old.sum(3), prob.reference), "reference")
        q24 = np.floor(actual*(1 << 24)).astype(np.int64)
        require((q24.sum((1, 3)) @ C).max() <= 15*(1 << 24)
                and q24.sum((1, 3)).max() <= (1 << 24), "rounded")
        v, _, _, _, _, score, cost = prob.value(x)
        z, _, used, _ = deliver(p, y, offers, amt, scale)
        worst[0] = max(worst[0], abs(z-score).max(), abs(used-cost).max())
        for tau in (.008, 0.):
            u = rng.normal(size=prob.d)*prob.upper
            delta = 2.e-7
            fd = sum(s*prob.objective(x+s*delta*u, tau)[0] for s in (-1., 1.))/(2*delta)
            worst[1] = max(worst[1], abs(prob.objective(x, tau)[1] @ u-fd))
        c = rng.normal(size=prob.d)
        other = linprog(-c, A_ub=prob.A, b_ub=prob.B,
                        bounds=list(zip(np.zeros_like(c), prob.upper)), method="highs")
        require(other.success, "full support")
        worst[2] = max(worst[2], abs(prob.price(c)[0]+other.fun))
        cap = expose(prob, x, 5.e-5)
        worst[3] = max(worst[3], cap["drift"])
        for t in (prob.hold, np.zeros_like(x), prob.project(rng.uniform(0., .2, prob.d))):
            worst[4] = max(worst[4], float(prob.value(t)[0]-v-cap["gap"]))
        total += 1
    require(total == 72 and (worst < [1.e-10, 4.e-6, 1.e-8, 1.e-10, 1.e-10]).all(), "checks")
    print(total, worst)


if __name__ == "__main__":
    verify()
