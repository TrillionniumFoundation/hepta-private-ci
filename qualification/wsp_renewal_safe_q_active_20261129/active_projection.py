"""Bounded dual working-set projection for the unchanged Q147 halfspaces."""
from fractions import Fraction
import math
import numpy as np

MAX_ROWS, MAX_ACTIVE = 200000, 147
MAX_SCANS, MAX_PIVOTS, MAX_SVDS = 512, 2048, 2048
MAX_EXACT_DEPENDENCY_ACTIVE, MAX_RATIONAL_BITS = 16, 4096
FEASIBILITY_TOL, GAP_TOL, RANK_RATIO = 1e-10, 1e-9, 1e-10


class SolverAbstained(ArithmeticError):
    """The bounded numerical solver made no infeasibility or optimum claim."""


def charge(work, key, count=1):
    work[key] = work.get(key, 0) + count


def refuse(work, reason):
    work["active_solver_refusal"] = reason
    raise SolverAbstained(reason)


def checked_fraction(value, work, budget):
    budget()
    charge(work, "exact_dependency_bit_checks")
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_RATIONAL_BITS:
        refuse(work, "dependent-row rational bit cap")
    return value


def exact_dependency(rows, row, work, budget):
    """Prove a dependent pending row over stored binary64 rationals, or refuse."""
    count, dimension = rows.shape
    if count > MAX_EXACT_DEPENDENCY_ACTIVE:
        refuse(work, "dependent-row exact fallback support cap")
    charge(work, "exact_dependency_attempts")
    table = [[checked_fraction(Fraction(float(rows[j, i])), work, budget)
              for j in range(count)]
             + [checked_fraction(Fraction(float(row[i])), work, budget)]
             for i in range(dimension)]
    for column in range(count):
        budget()
        pivot = next((i for i in range(column, dimension) if table[i][column]), None)
        if pivot is None:
            refuse(work, "active independence failed exact dependency check")
        table[column], table[pivot] = table[pivot], table[column]
        scale = table[column][column]
        normalized = []
        for value in table[column]:
            charge(work, "exact_dependency_rational_ops")
            normalized.append(checked_fraction(value / scale, work, budget))
        table[column] = normalized
        for i in range(dimension):
            budget()
            if i == column or not table[i][column]:
                continue
            scale = table[i][column]
            updated = []
            for value, pivot_value in zip(table[i], table[column]):
                charge(work, "exact_dependency_rational_ops")
                product = checked_fraction(scale * pivot_value, work, budget)
                charge(work, "exact_dependency_rational_ops")
                updated.append(checked_fraction(value - product, work, budget))
            table[i] = updated
    if any(any(v for v in r[:count]) or r[-1] for r in table[count:]):
        refuse(work, "small numerical residual is not exact row dependence")
    result = np.array([float(table[i][-1]) for i in range(count)])
    if not np.isfinite(result).all():
        refuse(work, "nonfinite exact-dependency coefficients")
    charge(work, "exact_dependencies_proved")
    return result


def solve_dual(matrix, rhs, work, budget):
    """Cold-start dual active set; final raw KKT tests are numerical only."""
    a, b = np.asarray(matrix, float), np.asarray(rhs, float)
    if a.ndim != 2:
        raise ValueError("matrix required")
    m, n = a.shape
    if not 0 < m <= MAX_ROWS or not 0 < n <= MAX_ACTIVE or b.shape != (m,):
        raise ValueError("bounded QP dimensions")
    if not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("finite QP required")
    budget()
    charge(work, "constraint_norm_rows", m)
    squares = np.sum(a * a, axis=1)
    if not np.isfinite(squares).all() or np.any(squares <= 0):
        raise ValueError("finite positive row norms required")
    lengths = np.sqrt(squares)
    multipliers, x, active, trace = np.zeros(m), np.zeros(n), [], []
    work["active_solver_trace"] = trace
    for scan in range(MAX_SCANS):
        budget()
        x = a.T @ multipliers
        residual = b - a @ x
        charge(work, "global_constraint_scans")
        charge(work, "global_scan_rows", m)
        charge(work, "global_scan_scalar_products", 2 * m * n)
        if not np.isfinite(x).all() or not np.isfinite(residual).all():
            refuse(work, "nonfinite full scan")
        primal = float(x @ x) / 2
        linear = float(b @ multipliers)
        charge(work, "global_objective_scalar_products", m + n)
        dual = linear - primal
        violation, gap = max(0.0, float(residual.max())), 2 * primal - linear
        if not all(math.isfinite(v) for v in (primal, dual, gap)):
            refuse(work, "nonfinite objective")
        trace.append(dict(scan=scan + 1, active=len(active), maximum_violation=violation,
                          primal=primal, dual=dual, gap=gap))
        if violation <= FEASIBILITY_TOL and abs(gap) <= GAP_TOL * (1 + primal):
            return x, multipliers, dict(converged=True, trace=trace,
                optimality_scope="numerical unchanged affine QP; exact policy gate is separate")
        eligible = residual > FEASIBILITY_TOL
        if not np.any(eligible):
            refuse(work, "raw feasibility passed but numerical complementarity did not")
        pending = int(np.argmax(np.where(eligible, residual / lengths, -np.inf)))
        if pending in active:
            refuse(work, "active equality drift exceeds original feasibility tolerance")
        pending_multiplier = 0.0
        while True:
            budget()
            if work.get("active_pivots", 0) >= MAX_PIVOTS:
                refuse(work, "fixed pivot cap")
            charge(work, "active_pivots")
            row, rows = a[pending], a[active]
            residual_pending = float(b[pending] - row @ x)
            if residual_pending <= FEASIBILITY_TOL and pending_multiplier > 0:
                if len(active) >= MAX_ACTIVE:
                    refuse(work, "active support cap")
                active.append(pending)
                charge(work, "active_row_additions")
                break
            dependent = False
            if active:
                if work.get("active_svd_calls", 0) >= MAX_SVDS:
                    refuse(work, "fixed SVD cap")
                charge(work, "active_svd_calls")
                charge(work, "active_svd_input_entries", rows.size)
                u, singular, vt = np.linalg.svd(rows, full_matrices=False)
                budget()
                if (not np.isfinite(singular).all() or singular[-1] <= RANK_RATIO * singular[0]):
                    refuse(work, "active numerical rank unconfirmed")
                coefficients = u @ ((vt @ row) / singular)
                z = row - rows.T @ coefficients
                # A second projection improves orthogonality without changing the QP.
                correction = u @ ((vt @ z) / singular)
                coefficients += correction
                z -= rows.T @ correction
                charge(work, "active_projection_matvec_calls", 6)
                if np.linalg.norm(z) <= RANK_RATIO * lengths[pending]:
                    coefficients = exact_dependency(rows, row, work, budget)
                    z, dependent = np.zeros(n), True
                elif (np.max(np.abs(rows @ z)) > 1e-9 * np.linalg.norm(rows) * np.linalg.norm(z)):
                    refuse(work, "projected direction orthogonality unconfirmed")
            else:
                coefficients, z = np.zeros(0), row.copy()
            if not np.isfinite(coefficients).all() or not np.isfinite(z).all():
                refuse(work, "nonfinite direction")
            denominator = float(z @ z)
            if not dependent and (not math.isfinite(denominator) or denominator <= 0):
                refuse(work, "projected curvature unconfirmed")
            full_step = math.inf if dependent else residual_pending / denominator
            blockers = [(float(multipliers[i] / r), i, j)
                        for j, (i, r) in enumerate(zip(active, coefficients)) if r > 0]
            partial_step, blocker, _ = min(blockers, default=(math.inf, -1, -1))
            step = min(partial_step, full_step)
            if not math.isfinite(step) or step < 0:
                refuse(work, "no finite dual-feasible step; infeasibility is not certified")
            previous_x = x.copy()
            values = multipliers[active] - step * coefficients
            pending_multiplier += step
            tolerance = 1e-12 * (1 + max(float(np.max(np.abs(values), initial=0)),
                                         abs(pending_multiplier)))
            if (not np.isfinite(values).all() or not math.isfinite(pending_multiplier)
                    or np.any(values < -tolerance)):
                refuse(work, "dual nonnegativity or finiteness lost")
            multipliers[active] = np.maximum(values, 0)
            multipliers[pending] = pending_multiplier
            if partial_step <= full_step:
                multipliers[blocker] = 0
            x = rows.T @ multipliers[active] + row * pending_multiplier
            charge(work, "active_reconstruction_scalar_products", (len(active) + 1) * n)
            if (not np.isfinite(x).all() or not np.isfinite(multipliers).all()
                    or np.linalg.norm(x - (previous_x + step * z))
                    > 1e-9 * (1 + np.linalg.norm(x))):
                refuse(work, "stationarity/primal-step consistency unconfirmed")
            work["active_solver_last_event"] = dict(pending=pending, step=step,
                pending_multiplier=pending_multiplier, dependent=dependent,
                partial=partial_step <= full_step)
            if partial_step <= full_step:
                multipliers[blocker] = 0
                active.remove(blocker)
                charge(work, "active_row_deletions")
            else:
                if len(active) >= MAX_ACTIVE:
                    refuse(work, "active support cap")
                active.append(pending)
                charge(work, "active_row_additions")
                break
    refuse(work, "fixed global scan cap")
