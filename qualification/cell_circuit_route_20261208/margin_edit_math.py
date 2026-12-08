"""One bounded margin LP and an exact weak-duality upper certificate."""

from fractions import Fraction
import math
import time
import warnings

import numpy as np
from scipy import sparse
from scipy.optimize import linprog

Q = 1 << 24


def dual_upper_bound(aq, eq, hq, b_scaled, inequality_dual, equality_dual):
    denominator = 2**40
    u = [max(0, int(round(-float(v) * denominator))) for v in inequality_dual]
    t = [int(round(-float(v) * denominator)) for v in equality_dual]
    residual = [0] * aq.shape[1]
    residual[-1] = Q * denominator
    for matrix, dual in ((aq.tocsr(), u), (eq.tocsr(), t)):
        for i, multiplier in enumerate(dual):
            for k in range(matrix.indptr[i], matrix.indptr[i + 1]):
                residual[int(matrix.indices[k])] -= int(matrix.data[k]) * multiplier
    support = 8 * sum(abs(v) for v in residual[:-1]) + 16 * abs(residual[-1])
    numerator = Q * (sum(int(v) * w for v, w in zip(hq, u)) + support)
    numerator += sum(int(v) * w for v, w in zip(b_scaled, t))
    bound = Fraction(numerator, denominator * Q**2)
    return {"inequality_dual_integer": u, "equality_dual_integer": t, "dual_denominator": denominator,
            "upper_numerator": str(bound.numerator), "upper_denominator": str(bound.denominator),
            "upper_bound_float_for_display": float(bound), "nonnegative_margin_infeasible_proved": bound < 0,
            "residual_box_support_integer": str(support),
            "verification": "exact weak duality including nonzero stationarity residual and parameter/gamma bounds"}


def solve_margin(designs, parent_q, labels):
    started = time.perf_counter_ns()
    count, width = designs[0].shape
    assert (count, width, len(designs), len(labels)) == (119, 513, 4, 111)
    scores = sparse.block_diag(designs, format="csr", dtype=np.int64)
    comparisons = []
    for i, target in enumerate(labels):
        for other in range(4):
            if other != target:
                comparisons.append(scores[other * count + i] - scores[target * count + i])
    margin_rows = sparse.hstack([sparse.vstack(comparisons), np.full((len(comparisons), 1), Q, dtype=np.int64)], format="csr")
    output_rows = sparse.hstack([scores, np.zeros((4 * count, 1), dtype=np.int64)], format="csr")
    aq = sparse.vstack([margin_rows, output_rows, -output_rows], format="csr", dtype=np.int64)
    guards = [math.ceil(Fraction(sum(abs(int(v)) for v in row), 2 * Q)) + 1 for q in designs for row in q]
    output_bounds_q24 = [8 * Q - v for v in guards]
    hq = [0] * len(comparisons) + output_bounds_q24 + output_bounds_q24
    protected = [a * count + i for a in range(4) for i in range(111, 119)]
    eq = output_rows[protected]
    b_scaled = [sum(int(x) * int(w) for x, w in zip(designs[a][i], parent_q[a]))
                for a in range(4) for i in range(111, 119)]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = linprog([0.] * (4 * width) + [-1.], A_ub=aq.astype(np.float64) / Q,
                         b_ub=np.asarray(hq, dtype=np.float64) / Q, A_eq=eq.astype(np.float64) / Q,
                         b_eq=np.asarray([v / Q**2 for v in b_scaled]), bounds=[(-8, 8)] * (4 * width) + [(-16, 16)],
                         method="highs", options={"primal_feasibility_tolerance": 1e-9, "dual_feasibility_tolerance": 1e-9})
    receipt = {"success": bool(result.success), "status": int(result.status), "message": result.message,
               "iterations": int(result.nit), "solver_wall_ns": time.perf_counter_ns() - started,
               "inequalities": aq.shape[0], "equalities": eq.shape[0], "variables": aq.shape[1],
               "maximum_output_guard_q24": max(guards), "warnings": [str(w.message) for w in caught]}
    if not result.success:
        return None, receipt
    receipt.update(gamma=float(result.x[-1]), coefficient_max_abs=float(np.max(np.abs(result.x[:-1]))),
                   inequality_violation_max=max(0., float(np.max((aq @ result.x - hq) / Q))),
                   equality_residual_max_abs=float(np.max(np.abs((eq @ result.x) / Q - np.asarray([v / Q**2 for v in b_scaled])))),
                   exact_dual_upper=dual_upper_bound(aq, eq, hq, b_scaled, result.ineqlin.marginals, result.eqlin.marginals))
    receipt["total_wall_ns_including_exact_certificate"] = time.perf_counter_ns() - started
    return result.x[:-1].reshape(4, width), receipt
