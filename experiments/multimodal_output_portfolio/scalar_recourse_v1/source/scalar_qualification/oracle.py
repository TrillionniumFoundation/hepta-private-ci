"""Independent eight-outcome scalar aggregation and SciPy bracketed roots.

No candidate threshold, reduced derivative, Newton iteration or symmetry is used
by value(). The full-policy formula follows the frozen upstream qualify.py.
"""
from itertools import product
import math

import numpy as np
from scipy.optimize import brentq


class Oracle:
    def __init__(self, evidence):
        self.e = evidence

    def brent(self, f, lo, hi, label):
        self.e.take("brent_attempts")
        def observed(x):
            self.e.take("brent_function_evaluations")
            y = float(f(x))
            self.e.state["last_brent_evaluation"] = dict(label=label, x=float(x), value=y)
            if not math.isfinite(y):
                raise ArithmeticError("nonfinite independent Brent residual")
            return y
        x, result = brentq(observed, lo, hi, xtol=5e-15,
                           rtol=4*np.finfo(float).eps, maxiter=128, full_output=True)
        if not result.converged:
            raise ArithmeticError("independent Brent did not converge")
        return float(x)

    def inverse(self, rhs, p):
        a, b = 1+p.dt*p.discount, p.dt*p.utility_curvature
        return self.brent(lambda x: a*x+b*(float(np.logaddexp(x, -x))-math.log(2))-rhs,
                          -32., 32., "H inverse")

    @staticmethod
    def marginal(s, alpha, price):
        denominator = -math.expm1(-alpha)
        output = -math.expm1(-alpha*s)/denominator
        derivative = (alpha/denominator)*math.exp(-alpha*s)
        return 2*(1-output)*derivative-price

    def late_share(self, alpha, price):
        self.e.take("late_brent_attempts")
        f = lambda s: self.marginal(s, alpha, price)
        if f(0.) <= 0:
            return 0.
        if f(1.) >= 0:
            return 1.
        return self.brent(f, 0., 1., "late marginal")

    def value(self, q, p):
        self.e.take("oracle_values")
        q = np.asarray(q, dtype=float)
        if q.shape != (5, 4) or not np.isfinite(q).all():
            raise ValueError("independent oracle needs a finite full policy")
        alpha = 51*p.budget/160
        output = lambda s: -np.expm1(-alpha*s)/(-np.expm1(-alpha))
        x, late = q[0], q[1:]
        price = p.budget*p.service_cost
        stopped = np.array([-np.sum((output(x)-np.eye(4)[j])**2) for j in range(4)])
        continued = np.array([self.inverse(
            -np.sum((output(x+late[j])-np.eye(4)[j])**2)-price*late[j].sum(), p)
            for j in range(4)])
        successors = np.concatenate((stopped, continued))
        probability = np.repeat([p.deadline_probability/4, (1-p.deadline_probability)/4], 4)
        mean = float(probability @ successors)
        norm2 = float(probability @ ((successors-mean)**2))/p.dt
        return self.inverse(mean-price*x.sum()
                            -p.dt*p.risk_weight*norm2/(math.sqrt(1+norm2)+1), p)

    def gamma(self, gradient, q):
        """Enumerate all 4 + 5**4 polytope vertices, not the support formula."""
        best, selected = -math.inf, None
        for i in range(4):
            self.e.take("gamma_vertices")
            vertex = np.zeros((5, 4)); vertex[0, i] = 1
            value = float(np.sum(gradient*vertex))
            if value > best:
                best, selected = value, vertex
        for choices in product(range(5), repeat=4):
            self.e.take("gamma_vertices")
            vertex = np.zeros((5, 4))
            for j, choice in enumerate(choices):
                if choice < 4:
                    vertex[j+1, choice] = 1
            value = float(np.sum(gradient*vertex))
            if value > best:
                best, selected = value, vertex
        return best-float(np.sum(gradient*q)), selected
