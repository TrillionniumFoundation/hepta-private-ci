"""Check the local preference match, global weight limits and a second portfolio Jacobian."""
import numpy as np
from bounded_market import Matched
from bounded_risk import curve, bounds, ce, compact, RATIOS, PIVOT
from rebalance_price import Market
from resource_opt import require
from test_rebalance import example


def run():
    rng = np.random.default_rng(41208)
    p = np.linspace(0., 1., 43)
    err = np.zeros(7)
    for r in RATIOS:
        m = curve(PIVOT, p, r)
        err[0] = max(err[0], abs(np.array(m)-curve(PIVOT, p, None)).max())
        y = rng.normal(0., 500., (378, len(p)))
        cost, slope, dd = curve(y, p, r)
        lo, hi = bounds(r)
        require(slope.min() >= lo-1.e-12 and slope.max() <= hi+1.e-12 and dd.min() >= 0., "range")
        for k in range(len(p)):
            err[1] = max(err[1], abs(ce(cost[0, k], p[k], r)-y[0, k]))
        w = rng.dirichlet(np.ones(len(y)))
        compact(slope[:, :, None]*w[:, None, None], w, np.arange(len(y)), r)
        # Attain the limiting bound in a two-point law with probabilities inversely weighted by slope.
        p0 = np.array([lo, hi])/(lo+hi)
        z = compact((p0*np.array([hi, lo]))[:, None, None], p0, np.arange(2), r)
        err[2] = max(err[2], abs(z["relative"]-z["minimum_relative"]))
    d = example(rng)
    x = rng.uniform(.01, .05, (16, 4, 6))
    x[:, :, 4:] *= 11.
    ref = Market(d)
    u, g, b, price = ref.value(x)
    a = Matched(d, None)
    v, h, *_ = a.value(x, fixed=price)
    err[3:5] = abs(u-v).max(), abs(g-h).max()
    for ratio in RATIOS:
        a = Matched(d, ratio)
        val, grad, _, price = a.value(x)
        for _ in range(4):
            direction = rng.standard_normal(x.shape)*.01
            def f(t):
                return a.law.expected(a.value(x+t*direction, False)[0], price)
            diff = (direction*grad).sum()
            err[5] = max(err[5], abs((f(1.e-5)-f(-1.e-5))/2.e-5-diff))
            err[6] = max(err[6], val.sum()+diff-f(1.))
    require(err.max() < 5.e-8, "comparison")
    print(err)


if __name__ == "__main__":
    run()
