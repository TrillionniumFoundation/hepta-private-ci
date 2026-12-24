"""Independent checks for robust retention, support prices and worst-person sensitivity."""
import numpy as np
from scipy.optimize import linprog
from av_opt import ETA
from bank_opt import deliver
from reserve_opt import Reserve, tasks
from resource_opt import aggregate, C, require
from test_bank import example


def check():
    data, p, y, offers, scale = example(56)
    data.update(prior=p, y=y, offers=offers, scale=scale, ids=np.arange(len(y)) % 8)
    rng = np.random.default_rng(703)
    shadow = rng.uniform(0., 1., (len(p), 4, 2, 4))
    n, total = 0, 0
    worst = np.zeros(6)
    for name, spec in tasks():
        a = shadow.copy()
        if spec[0] == "script":
            a[:, :, :, 0] = 0.
        scale_by = np.maximum(1., np.maximum(a.sum(1).max(2), (a.sum(1) @ C)/15.))
        data["shadow"] = a/scale_by[:, None, :, None]
        prob = Reserve(data, *spec)
        x = prob.project(rng.uniform(.001, .4, prob.d))
        old = prob.reference
        for control in (prob.hold, x, np.zeros_like(x)):
            u = prob.increments(control)
            require(prob.violation(control) < 1.e-10, "feasible")
            v, _, _, _, _, score, cost = prob.value(control)
            net, loss, used, path = deliver(p, y, offers, u, scale)
            worst[0] = max(worst[0], abs(score-net).max(), abs(cost-used).max())
            if control is prob.hold:
                worst[1] = max(worst[1], abs(u.sum(3)-old).max())
            if spec[-1] == "floor":
                val = []
                for person in prob.people:
                    z = net[data["ids"] == person].ravel()
                    val.append(aggregate(z, np.full(len(z), 1./len(z)), ETA)[0])
                worst[2] = max(worst[2], abs(min(val-prob.base)-v))
            total += 1
        c = rng.normal(size=prob.d)
        other = linprog(-c, A_ub=prob.A, b_ub=prob.B, bounds=list(zip(np.zeros_like(c), prob.upper)),
                        method="highs")
        require(other.success, "full LP")
        worst[3] = max(worst[3], abs(prob.price(c)[0]+other.fun))
        for tau in (0., .011):
            d = rng.normal(size=prob.d)*prob.upper
            h = 1.e-7
            fd = sum(s*prob.objective(x+s*h*d, tau)[0] for s in (-1., 1.))/(2*h)
            worst[4] = max(worst[4], abs(prob.objective(x, tau)[1] @ d-fd))
        b = prob.bound(x, .0002)
        for alt in (prob.hold, prob.project(rng.uniform(0., .9, prob.d))):
            worst[5] = max(worst[5], float(prob.value(alt)[0]-b["value"]-b["gap"]))
        # Worst hypothetical shadow, concentrated at the date with the largest multiplier.
        add = x[:prob.cut].reshape(prob.size, 4, 3)
        for route in prob.path:
            rate = x[prob.cut:][route]
            j = np.argmax(rate)
            out = add[route].sum((0, 2))
            for m in range(4):
                if spec[0] == "script" and m == 0:
                    continue
                pinned = out.copy()
                pinned[m] += rate[j]*min(1., 15./C[m])
                require(pinned.max() <= 1.+1.e-11 and pinned @ C <= 15.+1.e-11, "concentrated")
        n += 1
    require(n == 24 and total == 72 and np.all(worst < [1.e-10]*3+[1.e-8, 3.e-6, 1.e-10]), "checks")
    print(n, total, worst)


if __name__ == "__main__":
    check()
