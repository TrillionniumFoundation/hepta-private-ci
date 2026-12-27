"""Check source vectors, marginal prices, compressed oracle and one-source reduction."""
import numpy as np
from scipy.optimize import linprog
from bank_opt import Bank, tasks, design, deliver
from dates_data import geometry
from dates_opt import Allocation
from resource_opt import require
from test_dates import synthetic


def example(n=59):
    rng = np.random.default_rng(319)
    data = synthetic(n, rng)
    p = rng.uniform(size=(n, 14, 171))
    p[:, :, :27] /= p[:, :, :27].sum(2, keepdims=True)
    scale = np.array([.08, .14, .11, .09])
    target, prior = p[:, 0], p[:, 1]
    offers = p[:, 2:].reshape(n, 4, 3, 171)
    data["q"] = geometry(np.concatenate((offers[:, :, 0], prior[:, None]), 1), target, scale)
    return data, prior, target, offers, scale


def verify():
    rng = np.random.default_rng(1101)
    data, p, y, offers, scale = example()
    errors = np.zeros(5)
    tests = 0
    for key, spec in tasks():
        subset, risk, mode, group = spec
        selected = offers[:, :, ["RLH".index(k) for k in group]]
        gram = design(p, y, selected, scale)
        problem = Bank(data, *spec, gram)
        x = problem.project(rng.uniform(.01, .1, problem.d))
        v, w, q, g, a, score, cost = problem.value(x)
        net, loss, paid, _ = deliver(p, y, selected, problem.increments(x), scale)
        errors[0] = max(errors[0], abs(net-score).max(), abs(paid-cost).max(),
                        abs(1.-loss/scale-q.reshape(loss.shape)).max())
        c = rng.normal(size=problem.d)
        price = problem.price(c)[0]
        direct = linprog(-c, A_ub=problem.A, b_ub=problem.B,
                         bounds=list(zip(np.zeros_like(c), problem.upper)), method="highs")
        require(direct.success, "uncompressed")
        errors[1] = max(errors[1], abs(price+direct.fun))
        for tau in (0., .008):
            direction = rng.normal(size=problem.d)*problem.upper
            u = 2.e-7
            grad = problem.objective(x, tau)[1]
            numeric = sum(j*problem.objective(x+j*u*direction, tau)[0] for j in (-1, 1))/(2*u)
            errors[2] = max(errors[2], abs(grad @ direction-numeric))
        if group == "R":
            base = Allocation(data, subset, risk, "dist", mode)
            errors[3] = max(errors[3], abs(base.value(x)[0]-v),
                            abs(base.objective(x, .01)[1]-problem.objective(x, .01)[1]).max())
        upper = problem.bound(x, .0001)
        for _ in range(5):
            z = problem.project(rng.uniform(0., .2, problem.d))
            errors[4] = max(errors[4], problem.value(z)[0]-upper["value"]-upper["gap"])
        tests += 1
    require(tests == 48 and np.all(errors < [1.e-10, 1.e-8, 3.e-6, 1.e-10, 1.e-10]), "reference")
    print(tests, errors)


if __name__ == "__main__":
    verify()
