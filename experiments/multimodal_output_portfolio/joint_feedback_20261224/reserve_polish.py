"""Epigraph refinement for actor floors. Retain both the original path and all upper bounds."""
import numpy as np
from scipy.optimize import minimize
from dates_opt import Allocation
from reserve_price import expose
from resource_opt import require


def epigraph(p, start, tau, columns=None):
    use = (start > 1.e-9) & p.free if columns is None else columns
    A = p.A[:, use]
    rows = np.any(A > 0., 1)
    A, b = A[rows], p.B[rows]
    count = len(p.people)
    factor = 100.

    def expand(u):
        x = np.zeros(p.d)
        x[use] = u[:-1]
        return x

    def constraint(u):
        x = expand(u)
        _, _, _, _, _, y, _ = Allocation.value(p, x, tau)
        return (p.individual(y)[0]-p.base)*factor-u[-1]

    def jacobian(u):
        x = expand(u)
        _, _, _, gram, alpha, y, _ = Allocation.value(p, x, tau)
        _, local = p.individual(y)
        jac = np.empty((count, len(u)))
        for j in range(count):
            w = np.where((p.person == j)[:, None], local, 0.)
            jac[j, :-1] = factor*p.gradient(w.ravel(), gram, alpha)[use]
        jac[:, -1] = -1.
        return jac

    u = np.r_[start[use], 0.]
    u[-1] = constraint(u).min()-1.e-10
    objective = np.r_[np.zeros(len(u)-1), -1.]
    resource = np.column_stack((A, np.zeros(len(b))))
    opt = minimize(lambda z: (objective @ z, objective), u, jac=True, method="SLSQP",
                   bounds=[(0., 1.)]*(len(u)-1)+[(None, None)],
                   constraints=[dict(type="ineq", fun=lambda v: b-resource @ v,
                                     jac=lambda v: -resource),
                                dict(type="ineq", fun=constraint, jac=jacobian)],
                   options=dict(ftol=1.e-12, maxiter=180))
    x = p.project(expand(opt.x))
    return x, dict(columns=int(use.sum()), steps=int(opt.nit), status=int(opt.status), tau=tau)


def polish(p, x, original):
    ref = float(p.value(x)[0])
    require(p.violation(x) < 1.e-10 and abs(ref-original["value"]) < 1.e-10, "original")
    best = x.copy()
    rows = []
    upper = ref+original["gap"]
    checks = (0., 2.e-7, 5.e-9, 1.e-10) if p.kind == "floor" else (0.,)
    for tau in checks:
        note = dict(tau=tau)
        if tau:
            x, note = epigraph(p, best, tau)
        require(p.violation(x) < 1.e-10, "path constraints")
        price = expose(p, x, 5.e-5)
        upper = min(upper, price["value"]+price["gap"])
        if price["value"] > ref:
            best = x.copy()
            ref = price["value"]
        rows.append(dict(**note, support=price))
        if upper-ref < 1.e-8:
            break
    require(upper >= ref-1.e-10, "interval")
    return best, dict(value=ref, upper=upper, gap=max(0., upper-ref), passes=rows)
