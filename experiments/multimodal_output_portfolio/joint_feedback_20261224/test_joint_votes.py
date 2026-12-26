"""Compare with direct response enumeration and many unrelated feasible portfolios."""
import numpy as np
from audience_coupling import moment
from audience_utility import project
from debit import UNIT
from joint_votes import payload, Problem, solve, take
from resource_opt import require


def verify():
    rng = np.random.default_rng(7221)
    n, seed, t, policies = 12, 2, 4, 4
    w = rng.uniform(.1, 1., n)
    w /= w.sum()
    votes = rng.integers(0, 4, size=(n, 3, 6))
    votes[..., 2:] = 0
    votes[:, :, 0] += 1
    target = project(rng.uniform(.04, .23, (n, 378)))
    for i, r in enumerate((286, 308, 378)):
        target[:, r-6:r] = votes[:, i]/votes[:, i].sum(1)[:, None]
    out = project(rng.uniform(.03, .24, (n*seed*t*policies, 378))).reshape(n, seed, t, policies, 378)
    a = rng.uniform(.01, .04, (n, seed, t, policies, 4))
    flag = np.arange(n)%2
    scale = np.array([.3, .16, .18])
    data = payload(out, a, target, scale, votes, w, flag)
    worst = np.zeros(5)
    for feedback in (True, False):
        for robust in (True, False):
            p = Problem(data, feedback, policies, robust)
            x = rng.dirichlet(np.ones(policies), p.groups)
            values, gradient = p.moments(x, True)
            r, offset, support = p.evaluate(x)
            d = rng.normal(size=x.shape)
            d -= d.mean(1, keepdims=True)
            eps = 1.e-6
            diff = (p.moments(x+eps*d)[0]-p.moments(x-eps*d)[0])/(2.*eps)
            prod = np.einsum("ci,ci->c", gradient, d[p.g])
            worst[0] = max(worst[0], abs(prod-diff).max())
            content = np.einsum("nstij,ni->nstj", out, x[p.tag])
            costs = np.einsum("nstij,ni->nstj", a, x[p.tag])
            direct = np.mean([moment(content[:, j], costs[:, j]*UNIT, target, scale)
                              for j in range(seed)], 0)
            worst[1] = max(worst[1], abs(values-p.law.select(direct)).max())
            worst[2] = max(worst[2], abs(r["value"]-offset-(support*x).sum()))
            answer = solve(p, tolerance=1.e-7)
            for alt in rng.dirichlet(np.ones(policies), (12, p.groups)):
                z = p.evaluate(alt)[0]
                worst[3] = max(worst[3], offset+(support*alt).sum()-z["upper"],
                               answer["lower"]-z["upper"])
            worst[4] = max(worst[4], answer["ratio_gap"])
            if feedback:
                for k in range(2):
                    sub = Problem(take(data, flag == k), False, policies, robust)
                    require(abs(sub.moments(x[k:k+1])[0]-values[p.g == k]).max() < 1.e-12, "partition")
    require((worst < [1.e-8, 1.e-11, 1.e-11, 1.e-10, 1.e-6]).all(), "test")
    print(worst)


if __name__ == "__main__":
    verify()
