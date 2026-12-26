"""Independent Gibbs-channel and simplex checks for the information lower bound."""
from collections import Counter
from fractions import Fraction
import math
import numpy as np
from scipy.optimize import minimize
from resource_opt import require
from spoken_rate import bits, bounds, grouped, success, uniform, compute, F


def check():
    worst = 0.
    for sizes in ([30, 20, 10], [30, 15, 15], [15, 15, 15, 15], [59, 1], [44, 7, 5, 3, 1]):
        p = np.array(sizes)/60.
        law = [(sorted(Counter(sizes).items(), reverse=True), 60)]
        for target in (10, 25, 50, 75, 90, 99):
            a = bounds(law, F(target, 100))
            if a["free"]:
                require(target/100 <= p.max(), "no information")
                continue
            lam = float(F(*a["multiplier"]))
            price = math.log2(1.+lam)
            def fun(v):
                return -float(p @ np.log1p(lam*v)), -p*lam/(1.+lam*v)
            r = minimize(fun, p, jac=True, method="SLSQP", bounds=[(0., 1.)]*len(p),
                  constraints=[dict(type="eq", fun=lambda v: v.sum()-1., jac=lambda v: np.ones_like(p))],
                  options=dict(ftol=1.e-13, maxiter=300))
            require(r.success, "numerical solution")
            predicted = target/100.*price+r.fun/math.log(2.)
            worst = max(worst, abs(predicted-a["bits"][0]*1.e-12))
            # Derive an explicit stochastic encoder via its independently optimized output law.
            q = r.x
            channel = q[None, :]*(1.+np.eye(len(p))*lam)
            channel /= channel.sum(1, keepdims=True)
            marginal = p @ channel
            ratio = np.divide(channel, marginal[None], out=np.ones_like(channel), where=channel > 0.)
            info = (p[:, None]*channel*np.log2(ratio)).sum()
            hit = float(p @ np.diag(channel))
            require(abs(hit-target/100.) < 1.e-6 and abs(info-predicted) < 1.e-5 and
                    abs(q-marginal).max() < 1.e-6, "achievability")
    require(worst < 2.e-10, "interval")
    for n, d in ((2, 1), (5, 4), (121543, 8769), (2**150+1, 37)):
        interval = bits(F(n, d)).report(12)
        value = math.log2(n/d)*1.e12
        require(interval[0]-.03 <= value <= interval[1]+.03, "log enclosure")
    print("checked Gibbs rows", worst)


if __name__ == "__main__":
    check()
