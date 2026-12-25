"""Post-hoc statistics diagnostics; no model or collocation implementation."""
from fractions import Fraction as F
import math
import numpy as np


def rational(value):
    return F(float(value))


def fraction_record(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def interval(lower, upper):
    assert lower <= upper
    return {"lower": math.nextafter(float(lower), -math.inf),
            "upper": math.nextafter(float(upper), math.inf),
            "lower_exact": fraction_record(lower), "upper_exact": fraction_record(upper)}


def exact_ldl(matrix, diagonal_shift, counters):
    """Exact rational LDL proves the proposed lower eigenvalue bound."""
    counters["exact_rational_ldl_factorizations"] += 1
    size = len(matrix)
    lower = [[F(0) for _ in range(size)] for _ in range(size)]
    diagonal = []
    for i in range(size):
        lower[i][i] = F(1)
        for j in range(i):
            value = matrix[i][j] - sum(
                (lower[i][k] * diagonal[k] * lower[j][k] for k in range(j)), F(0))
            lower[i][j] = value / diagonal[j]
        pivot = matrix[i][i] - diagonal_shift - sum(
            (lower[i][k] ** 2 * diagonal[k] for k in range(i)), F(0))
        if pivot <= 0:
            raise ArithmeticError("exact LDL did not prove the proposed positive shift")
        diagonal.append(pivot)
    return diagonal


class Gram:
    def __init__(self, gram, rhs, y_square, rows, counters):
        self.g = np.asarray(gram, dtype=np.float64)
        self.rhs = np.asarray(rhs, dtype=np.float64)
        self.t, self.rows, self.counters = rational(y_square), rows, counters
        if self.g.shape != (8, 8) or self.rhs.shape != (8,) or rows != 20480:
            raise ValueError("unexpected fixed collocation dimensions")
        if not np.array_equal(self.g, self.g.T):
            raise ValueError("stored Gram matrix is not exactly symmetric")
        self.G = [[rational(x) for x in row] for row in self.g]
        self.b = [rational(x) for x in self.rhs]
        n, unit, absolute = 2 * rows + 2, F(1, 2**53), F(1, 2**1075)
        self.gamma, self.zeta = n * unit / (1 - n * unit), n * absolute / (1 - n * unit)
        self.U = [(self.G[j][j] + self.zeta) / (1 - self.gamma) for j in range(8)]
        self.Uy = (self.t + self.zeta) / (1 - self.gamma)
        assert min(self.U + [self.Uy]) > 0

    def quadratic(self, vector):
        self.counters["exact_rational_quadratic_evaluations"] += 1
        c = [rational(x) for x in vector]
        value = sum((c[i] * self.G[i][j] * c[j]
                     for i in range(8) for j in range(8)), F(0))
        return value - 2 * sum((c[i] * self.b[i] for i in range(8)), F(0)) + self.t

    def rounding_error(self, vector):
        absolute = [abs(rational(x)) for x in vector]
        norm = sum(absolute, F(0))
        weighted = sum((absolute[j] * self.U[j] for j in range(8)), F(0))
        return 2 * self.gamma * (norm * weighted + self.Uy) + self.zeta * (1 + norm) ** 2

    def residual_record(self, vector):
        value, error = self.quadratic(vector), self.rounding_error(vector)
        return {"coefficients": np.asarray(vector).tolist(),
                "saved_aggregate_mse_exact_rational_evaluation": float(value / self.rows),
                "accumulation_mse_error_upper": math.nextafter(float(error / self.rows), math.inf),
                "actual_binary64_rows_mse_interval": interval((value - error) / self.rows,
                                                            (value + error) / self.rows)}

    def solve(self, indices, rhs):
        self.counters["numpy_linear_solve_calls"] += 1
        return np.linalg.solve(self.g[np.ix_(indices, indices)], rhs)

    def unconstrained(self):
        self.counters["offline_ols_problems"] += 1
        coefficients = self.solve(list(range(8)), self.rhs)
        self.counters["numpy_symmetric_eigenvalue_calls"] += 1
        proposed = rational(float(np.linalg.eigvalsh(self.g)[0]) * 0.5)
        if proposed <= 0:
            raise ArithmeticError("nonpositive proposed Gram lower bound")
        pivots = exact_ldl(self.G, proposed, self.counters)
        entry_error = self.gamma * max(self.U) + self.zeta
        true_lower = proposed - 8 * entry_error
        if true_lower <= 0:
            raise ArithmeticError("rounding consumes the Gram spectral lower bound")
        c = [rational(x) for x in coefficients]
        gradient = [sum((self.G[i][j] * c[j] for j in range(8)), F(0)) - self.b[i]
                    for i in range(8)]
        rhs_error = self.gamma * (max(self.U) + self.Uy) / 2 + self.zeta
        true_gradient_bound = max(map(abs, gradient)) + entry_error * sum(map(abs, c)) + rhs_error
        record = self.residual_record(coefficients)
        value, error = self.quadratic(coefficients), self.rounding_error(coefficients)
        lower = (value - error - 8 * true_gradient_bound**2 / true_lower) / self.rows
        upper = (value + error) / self.rows
        record.update(optimum_mse_interval=interval(lower, upper),
                      gram_shift_exact=fraction_record(proposed),
                      shifted_ldl_positive_pivots_exact=[fraction_record(x) for x in pivots],
                      true_gram_eigenvalue_lower_exact=fraction_record(true_lower),
                      true_gradient_infinity_upper_exact=fraction_record(true_gradient_bound),
                      gamma_exact=fraction_record(self.gamma), zeta_exact=fraction_record(self.zeta),
                      scope="new unconstrained regression diagnostic on stored statistics; no model patch")
        return coefficients, record, (lower, upper)

    def constrained(self, unconstrained, gain_min=1e-8):
        """Four active sets for two positive-gain constraints, with zero ridge."""
        self.counters["offline_positive_gain_qp_problems"] += 1
        candidates = []
        for mask in range(4):
            self.counters["offline_active_set_cases"] += 1
            fixed = [6 + j for j in range(2) if mask & (1 << j)]
            free = [j for j in range(8) if j not in fixed]
            if not fixed:
                coefficients = unconstrained.copy()
                self.counters["offline_active_cases_reusing_ols"] += 1
            else:
                coefficients = np.zeros(8)
                coefficients[fixed] = gain_min
                right = self.rhs[free] - self.g[np.ix_(free, fixed)] @ coefficients[fixed]
                coefficients[free] = self.solve(free, right)
            gradient = self.g @ coefficients - self.rhs
            tolerance = 1e-10 * (1 + float(np.max(np.abs(self.rhs))))
            primal = bool(np.all(coefficients[6:] >= gain_min))
            free_error = float(np.max(np.abs(gradient[free])))
            active_min = float(np.min(gradient[fixed])) if fixed else None
            valid = primal and free_error <= tolerance and (not fixed or active_min >= -tolerance)
            record = self.residual_record(coefficients)
            record.update(active_gain_mask=mask, primal_valid=primal,
                          free_stationarity_max=free_error, active_gradient_min=active_min,
                          kkt_tolerance=tolerance, kkt_valid=bool(valid))
            candidates.append(record)
        valid = [entry for entry in candidates if entry["kkt_valid"]]
        if not valid:
            raise ArithmeticError("no numerical KKT-valid zero-ridge diagnostic")
        chosen = min(valid, key=lambda item: item["saved_aggregate_mse_exact_rational_evaluation"])
        return {"scope": "new post-hoc zero-ridge QP diagnostic; not a native candidate or tested model",
                "active_set_candidates": candidates, "chosen": chosen}
