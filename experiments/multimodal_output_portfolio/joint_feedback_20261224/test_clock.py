"""Synthetic checks for unknown-horizon regret, prices and fixed clock responses."""
import numpy as np

from clock_opt import Clock, at_clock, induced, choices
from test_dates import synthetic
from resource_opt import require


def test():
    rng = np.random.default_rng(84122)
    data = synthetic(85, rng)
    count, errors = 0, np.zeros(3)
    for _ in range(100):
        a, b = rng.normal(size=(2, 4))
        p = rng.dirichlet(np.ones(4))
        v = at_clock(a, p)-at_clock(b, p)
        require(min(a-b) <= v+1.e-12 and max(a-b) >= v-1.e-12, "envelope")
        law = induced(p, a)
        require(at_clock(b, law) <= at_clock(a, law)+p @ (b-a)+1.e-12, "upper tangent")
        eps = 1.e-6
        sens = (at_clock(a+eps*b, law)-at_clock(a-eps*b, law))/(2*eps)
        errors[0] = max(errors[0], abs(sens-p @ b))
        count += 3
    for _, spec in choices():
        problem = Clock(data, spec)
        x = problem.project(rng.uniform(.01, .14, problem.d))
        t = rng.normal(size=problem.d)*problem.upper
        tau = .005
        v, w, _, g, a, *_ = problem.details(x, tau)
        h = problem.support_rows(w, g, a)
        eps = 1.e-6
        d = sum(j*problem.details(x+j*eps*t, tau)[0] for j in (-1., 1.))/(2*eps)
        errors[1] = max(errors[1], float(abs(d-h @ t).max()))
        target = v+rng.normal(size=4)*.01
        r = problem.certify(x, target, tau)
        fixed = Clock(data, spec, np.array(r["law"]))
        ref = fixed.value(x)[0]
        for _ in range(10):
            z = problem.project(rng.uniform(0., .3, problem.d))
            require(min(problem.details(z, 0.)[0]-target) <= r["value"]+r["gap"]+1.e-11, "minimax")
            require(fixed.value(z)[0] <= ref+r["slope"]+r["smooth"]+1.e-11, "clock")
            count += 2
        if spec[-1] == "single":
            opt = problem.robust(target, x)
            fixed = Clock(data, spec, np.array(opt["law"]))
            alternative = fixed.fit()
            gain = alternative["value"]-fixed.value(opt["x"])[0]
            require(-alternative["gap"]-1.e-10 <= gain <= opt["gap"]+1.e-10, "refit")
            errors[2] = max(errors[2], opt["gap"])
            count += 1
    require(errors[0] < 1.e-8 and errors[1] < 1.e-7 and errors[2] < 1.e-5, "errors")
    print(count, errors)


if __name__ == "__main__":
    test()
