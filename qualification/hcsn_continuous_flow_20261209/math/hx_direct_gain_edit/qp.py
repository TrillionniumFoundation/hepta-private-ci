"""Finite joint ridge edit for linear weights and two normalized gains.

All weight columns (including a supplied constant column) and both normalized
gains are regularized. The candidate uses one large Cholesky factorization,
one two-variable solve, and three analytic edge minimizations. No autodiff
framework, backward API or iterative gradient optimizer is used.
"""
from fractions import Fraction
import math
import time

import numpy as np
from scipy.linalg import solve_triangular


class NumericalQPError(ArithmeticError):
    def __init__(self, message, operations=None):
        super().__init__(message)
        self.operations = dict(operations or {})


def triangle_constants(epsilon):
    epsilon = float(epsilon)
    if not math.isfinite(epsilon) or not 0 < epsilon < 1/3:
        raise ValueError("Require 0 < epsilon < 1/3")
    exact_e = Fraction.from_float(epsilon)
    cap, high = float(1-exact_e), float(1-2*exact_e)
    if Fraction.from_float(cap) != 1-exact_e or Fraction.from_float(high) != 1-2*exact_e:
        raise ValueError("This float64 interface requires exactly representable triangle endpoints")
    return epsilon, cap, high


def feasible_exact(u, epsilon):
    if len(u) != 2 or not all(math.isfinite(float(v)) for v in u):
        return False
    a, b = (Fraction.from_float(float(v)) for v in u)
    e = Fraction.from_float(float(epsilon))
    return a >= e and b >= e and a+b <= 1-e


def active_constraints_exact(u, epsilon):
    a, b = (Fraction.from_float(float(v)) for v in u)
    e = Fraction.from_float(float(epsilon))
    return [i for i, equality in enumerate((a == e, b == e, a+b == 1-e)) if equality]


def raw_coordinates(u):
    u = np.asarray(u, dtype=np.float64)
    u0_exact = Fraction(1)-Fraction.from_float(float(u[0]))-Fraction.from_float(float(u[1]))
    u0 = float(u0_exact)
    if u0 <= 0 or not np.isfinite(u).all() or np.any(u <= 0):
        raise NumericalQPError("Positive finite three-way gains required")
    logits = np.array((math.log(float(u[0])/u0), math.log(float(u[1])/u0)))
    all_logits = np.concatenate(([0.0], logits))
    exp_values = np.exp(all_logits-float(np.max(all_logits)))
    reconstructed = exp_values/float(np.sum(exp_values))
    return {"u_0": u0, "raw_gain_logits": logits.tolist(),
            "softmax_roundtrip": reconstructed.tolist(),
            "softmax_roundtrip_max_error": float(np.max(np.abs(reconstructed-np.r_[u0, u])))}


def _edge_point(edge, alpha, epsilon, cap, high):
    span = high-epsilon
    if edge == 0:
        raw = np.array((epsilon, epsilon+alpha*span))
        point = raw.copy()
    elif edge == 1:
        raw = np.array((epsilon+alpha*span, epsilon))
        point = raw.copy()
    else:
        raw = np.array((high-alpha*span, epsilon+alpha*span))
        first = float(raw[0])
        second = cap-first
        if first <= cap/2:
            # second is the larger component, so cap-second is exact by
            # Sterbenz's lemma. The stored components sum to the exact cap.
            first = cap-second
        point = np.array((first, second))
    if not feasible_exact(point, epsilon):
        raise NumericalQPError("An edge point is not exactly feasible in binary64")
    return point, (point-raw).tolist()


def solve_gain_qp(H, B, z, regularization, epsilon=1/16):
    """Return all edited coefficients/gains and every finite candidate.

    The qualified triangle uses epsilon=1/16. Other exactly representable
    endpoints are accepted by the API but are not covered by this roster.
    H must already include the constant column if a bias is required.
    """
    started, cpu_started = time.perf_counter(), time.process_time()
    operations = {"large_cholesky_attempts": 0, "large_cholesky_completed": 0,
                  "triangular_solves": 0, "reduced_2x2_solves": 0,
                  "edge_minimizations": 0, "full_objective_evaluations": 0,
                  "backward_calls": 0}
    H = np.array(H, dtype=np.float64, copy=True, order="C")
    B = np.array(B, dtype=np.float64, copy=True, order="C")
    z = np.array(z, dtype=np.float64, copy=True)
    lam = float(regularization)
    epsilon, cap, high = triangle_constants(epsilon)
    if H.ndim != 2 or B.shape != (H.shape[0], 2) or z.shape != (H.shape[0],) or H.shape[1] < 1:
        raise ValueError("Require H[n,d], B[n,2], z[n] and at least one weight")
    if not (H.shape[0] > 0 and all(np.isfinite(a).all() for a in (H, B, z))
            and math.isfinite(lam) and lam > 0):
        raise ValueError("Finite arrays and positive regularization required")
    try:
        A = H.T@H + lam*np.eye(H.shape[1])
        rhs = H.T@np.column_stack((z, B))
        operations["large_cholesky_attempts"] += 1
        chol = np.linalg.cholesky(A)
        operations["large_cholesky_completed"] += 1
        intermediate = solve_triangular(chol, rhs, lower=True, check_finite=True)
        operations["triangular_solves"] += 1
        solved = solve_triangular(chol.T, intermediate, lower=False, check_finite=True)
        operations["triangular_solves"] += 1
        w0, WB = solved[:, 0], solved[:, 1:]
        raw_S = B.T@(B-H@WB) + lam*np.eye(2)
        S = 0.5*(raw_S+raw_S.T)
        t = B.T@(z-H@w0)
        determinant = math.fsum((float(S[0, 0]*S[1, 1]), -float(S[0, 1]*S[0, 1])))
        if not (np.isfinite(S).all() and np.isfinite(t).all() and S[0, 0] > 0 and determinant > 0):
            raise NumericalQPError("The reduced quadratic is not numerically positive definite", operations)
        u_free = np.linalg.solve(S, t)
        operations["reduced_2x2_solves"] += 1
        candidates = []

        def append_candidate(source, u, details):
            if not feasible_exact(u, epsilon):
                raise NumericalQPError("An infeasible candidate reached objective evaluation", operations)
            w = w0-WB@u
            residual = H@w+B@u-z
            objective = 0.5*(float(residual@residual)+lam*(float(w@w)+float(u@u)))
            operations["full_objective_evaluations"] += 1
            if not (np.isfinite(w).all() and np.isfinite(residual).all() and math.isfinite(objective)):
                raise NumericalQPError("Nonfinite joint solution/objective", operations)
            candidates.append({"source": source, "u": u.tolist(), "w": w.tolist(),
                               "objective": objective, "design_residual": residual.tolist(),
                               "active_constraints": active_constraints_exact(u, epsilon), **details})

        free_feasible = feasible_exact(u_free, epsilon)
        if free_feasible:
            append_candidate("unconstrained", u_free, {})
        vertices = (np.array((epsilon, epsilon)), np.array((high, epsilon)), np.array((epsilon, high)))
        edges = ((vertices[0], vertices[2]), (vertices[0], vertices[1]), (vertices[1], vertices[2]))
        for edge, (v, endpoint) in enumerate(edges):
            d = endpoint-v
            denominator = float(d@S@d)
            if not math.isfinite(denominator) or denominator <= 0:
                raise NumericalQPError("Nonpositive edge curvature", operations)
            alpha_unclipped = float(d@(t-S@v))/denominator
            alpha = min(1.0, max(0.0, alpha_unclipped))
            operations["edge_minimizations"] += 1
            u, adjustment = _edge_point(edge, alpha, epsilon, cap, high)
            append_candidate("edge_"+str(edge), u,
                             {"edge_index": edge, "edge_alpha_unclipped": alpha_unclipped,
                              "edge_alpha": alpha, "edge_curvature": denominator,
                              "binary_endpoint_adjustment": adjustment})
        best_index = min(range(len(candidates)), key=lambda i: candidates[i]["objective"])
        best = candidates[best_index]
        u = np.array(best["u"])
        w = np.array(best["w"])
        return {
            "w": best["w"], "u": best["u"], "theta": np.r_[w, u].tolist(),
            "objective": best["objective"], "design_residual": best["design_residual"],
            "active_constraints": best["active_constraints"],
            "selected_candidate_index": best_index, "candidates": candidates,
            "unconstrained_u": u_free.tolist(), "unconstrained_feasible": free_feasible,
            "epsilon": epsilon, "regularization": lam, "exact_binary_triangle_feasible": True,
            "reduced": {"S": S.tolist(), "t": t.tolist(), "determinant": determinant,
                        "pre_symmetrization_max_asymmetry": float(np.max(np.abs(raw_S-raw_S.T)))},
            "operations": operations, "raw_coordinates": raw_coordinates(u),
            "wall_seconds": time.perf_counter()-started,
            "process_cpu_seconds": time.process_time()-cpu_started,
            "backward_count_basis": "No autodiff dependency or backward API in this algorithm; source/runtime import checks accompany qualification.",
        }
    except NumericalQPError as exc:
        exc.evidence = {"operations": dict(operations),
                        "partial_candidates": locals().get("candidates", []),
                        "wall_seconds": time.perf_counter()-started,
                        "process_cpu_seconds": time.process_time()-cpu_started}
        raise
    except (np.linalg.LinAlgError, FloatingPointError, OverflowError, ZeroDivisionError) as exc:
        failure = NumericalQPError("Numerical linear-algebra failure: "+str(exc), operations)
        failure.evidence = {"operations": dict(operations),
                            "partial_candidates": locals().get("candidates", []),
                            "wall_seconds": time.perf_counter()-started,
                            "process_cpu_seconds": time.process_time()-cpu_started}
        raise failure from exc


def edit_controller(features, B, z, regularization, epsilon=1/16):
    """Append and regularize a constant column, then edit every coefficient."""
    features = np.asarray(features, dtype=np.float64)
    if features.ndim != 2:
        raise ValueError("features must be a two-dimensional row matrix")
    H = np.column_stack((features, np.ones(features.shape[0])))
    result = solve_gain_qp(H, B, z, regularization, epsilon)
    result["feature_weights"] = result["w"][:-1]
    result["bias"] = result["w"][-1]
    result["constant_column_regularized"] = True
    return result
