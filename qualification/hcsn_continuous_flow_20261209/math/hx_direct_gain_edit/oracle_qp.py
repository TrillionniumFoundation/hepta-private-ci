"""Independent full-space high-precision KKT enumeration for qualification.

No candidate solver, Schur coefficients, solution or active set is imported.
Inputs are interpreted as their exact binary floating-point values.
"""
import itertools

import mpmath as mp


def real(value):
    return mp.mpf(float(value))


def infinity_vector(values):
    return max((abs(v) for v in values), default=mp.mpf(0))


def infinity_matrix(matrix):
    return max((mp.fsum(abs(matrix[i, j]) for j in range(matrix.cols))
                for i in range(matrix.rows)), default=mp.mpf(0))


def full_problem(H, B, z, regularization, epsilon):
    rows = [list(h)+list(b) for h, b in zip(H, B)]
    D = mp.matrix([[real(x) for x in row] for row in rows])
    target = mp.matrix([real(x) for x in z])
    lam, eps = real(regularization), real(epsilon)
    size = D.cols
    F = D.T*D + lam*mp.eye(size)
    rhs = D.T*target
    A = mp.zeros(3, size)
    A[0, size-2], A[1, size-1] = -1, -1
    A[2, size-2], A[2, size-1] = 1, 1
    limits = mp.matrix([-eps, -eps, 1-eps])
    return D, target, lam, F, rhs, A, limits


def objective(D, target, lam, theta):
    residual = D*theta-target
    return (mp.fsum(v*v for v in residual)+lam*mp.fsum(v*v for v in theta))/2


def solve_full_kkt(H, B, z, regularization, epsilon, *, digits=80):
    with mp.workdps(digits):
        D, target, lam, F, rhs, A, limits = full_problem(H, B, z, regularization, epsilon)
        size = F.rows
        tolerance = mp.mpf("1e-60")
        records, admitted = [], []
        sets = [()]+[(i,) for i in range(3)]+list(itertools.combinations(range(3), 2))
        for active in sets:
            record = {"active_system": list(active)}
            try:
                count = len(active)
                KKT = mp.zeros(size+count)
                vector = mp.zeros(size+count, 1)
                for i in range(size):
                    vector[i] = rhs[i]
                    for j in range(size):
                        KKT[i, j] = F[i, j]
                for k, constraint in enumerate(active):
                    vector[size+k] = limits[constraint]
                    for j in range(size):
                        KKT[j, size+k] = A[constraint, j]
                        KKT[size+k, j] = A[constraint, j]
                answer = mp.lu_solve(KKT, vector)
                theta = mp.matrix([answer[i] for i in range(size)])
                multipliers = mp.zeros(3, 1)
                for k, constraint in enumerate(active):
                    multipliers[constraint] = answer[size+k]
                slack = limits-A*theta
                stationarity = F*theta-rhs+A.T*multipliers
                primal_violation = max(mp.mpf(0), -min(slack))
                dual_violation = max(mp.mpf(0), -min(multipliers))
                value = objective(D, target, lam, theta)
                scale = 1+infinity_vector(rhs)+infinity_matrix(F)*infinity_vector(theta)
                stationarity_scaled = infinity_vector(stationarity)/scale
                complementarity_scaled = max(abs(multipliers[i]*slack[i]) for i in range(3))/(1+abs(value))
                valid = (primal_violation <= tolerance and dual_violation <= tolerance
                         and stationarity_scaled <= tolerance and complementarity_scaled <= tolerance)
                record.update({"theta": list(theta), "multipliers": list(multipliers),
                               "constraint_slacks": list(slack), "objective": value,
                               "primal_violation": primal_violation, "dual_violation": dual_violation,
                               "stationarity_scaled": stationarity_scaled,
                               "complementarity_scaled": complementarity_scaled, "valid": bool(valid)})
                if valid:
                    admitted.append(record)
            except Exception as exc:
                record.update({"valid": False, "exception": type(exc).__name__+": "+str(exc)})
            records.append(record)
        if not admitted:
            failure = ArithmeticError("No feasible full KKT system was found")
            failure.evidence = {"digits": digits, "all_active_systems": records}
            raise failure
        selected = min(admitted, key=lambda item: item["objective"])
        active_geometry = [i for i, slack in enumerate(selected["constraint_slacks"])
                           if abs(slack) <= mp.mpf("1e-55")]
        return {"digits": digits, "theta": selected["theta"],
                "multipliers": selected["multipliers"], "objective": selected["objective"],
                "active_constraints": active_geometry,
                "stationarity_scaled": selected["stationarity_scaled"],
                "complementarity_scaled": selected["complementarity_scaled"],
                "primal_violation": selected["primal_violation"],
                "dual_violation": selected["dual_violation"], "all_active_systems": records,
                "valid_system_count": len(admitted)}


def inspect_candidate_kkt(H, B, z, regularization, epsilon, theta, multipliers, *, digits=80):
    with mp.workdps(digits):
        D, target, lam, F, rhs, A, limits = full_problem(H, B, z, regularization, epsilon)
        parameter = mp.matrix([real(v) for v in theta])
        dual = mp.matrix([mp.mpf(v) for v in multipliers])
        slack = limits-A*parameter
        gradient = F*parameter-rhs+A.T*dual
        value = objective(D, target, lam, parameter)
        scale = 1+infinity_vector(rhs)+infinity_matrix(F)*infinity_vector(parameter)
        return {"objective": value, "stationarity_scaled": infinity_vector(gradient)/scale,
                "complementarity_scaled": max(abs(dual[i]*slack[i]) for i in range(3))/(1+abs(value)),
                "constraint_slacks": list(slack), "design_residual": list(D*parameter-target)}
