"""Admissibility gate and exact local parameter projection for the frozen HX cell.

This versioned wrapper does not change the archived reference implementation.
See THEORY.md for the sufficient domain and what an unqualified result means.
"""
from dataclasses import asdict, replace
from itertools import combinations
from pathlib import Path
import importlib.util
import math
import sys

import numpy as np


REFERENCE_PATH = (
    Path(__file__).resolve().parents[2]
    / "hcsn_reset_identification_20261204/hx_reset_bridge/native_source"
    / "theory/he_xiong_reference.py"
)
_spec = importlib.util.spec_from_file_location("_hx_admissibility_reference", REFERENCE_PATH)
reference = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = reference
_spec.loader.exec_module(reference)
Parameters = reference.Parameters


def assess(cell):
    """Separate proved-invalid local fit, sufficient admission, and unknown cases."""
    p = cell.params
    recovery = p.recovery * cell.boundary / p.maturity
    face = p.aggregate_face / p.maturity
    perpetuity = p.annual_coupon / (p.maturity * cell.q)
    cashflow_at_boundary = cell.source(0.0)
    report = {
        "parameters": asdict(p),
        "boundary": cell.boundary,
        "boundary_cashflow": cashflow_at_boundary,
        "right_second_log_margin_derivative": -2 * cashflow_at_boundary / p.volatility**2,
        "recovery_payoff": recovery,
        "face_payoff": face,
        "coupon_perpetuity": perpetuity,
        "recovery_face_slack": face - recovery,
        "recovery_perpetuity_slack": perpetuity - recovery,
    }
    scale = max(1.0, abs(cashflow_at_boundary), face, perpetuity)
    if cashflow_at_boundary > 1e-12 * scale:
        report.update(status="rejected_local_qvi", reason="Positive boundary cash flow makes smooth-fit equity negative immediately above the boundary.")
    elif recovery <= min(face, perpetuity) and cashflow_at_boundary < 0:
        report.update(status="admitted_monotone_payoff", reason="Recovery does not exceed either face payoff or coupon perpetuity; the monotone-reward verification applies.")
    else:
        report.update(status="outside_proved_domain", reason="The sufficient payoff ordering is not satisfied; this alone does not prove that the model is invalid.")
    return report


class AdmissibilityError(ValueError):
    def __init__(self, report):
        self.report = report
        super().__init__(report["status"] + ": " + report["reason"])


class AdmissibleRolloverCell(reference.RolloverCell):
    """Original cell admitted only on the proved monotone-payoff domain."""
    def __init__(self, params=Parameters()):
        super().__init__(params)
        self.admissibility = assess(self)
        if self.admissibility["status"] != "admitted_monotone_payoff":
            raise AdmissibilityError(self.admissibility)


def boundary_coefficients(p):
    """Return a_C,a_P such that B=a_C*C+a_P*P with other parameters fixed."""
    if not all(math.isfinite(v) for v in asdict(p).values()):
        raise ValueError("Parameters must be finite.")
    if min(p.rate, p.dividend, p.volatility, p.maturity) <= 0:
        raise ValueError("Positive kinetic parameters are required.")
    if p.premium < 0 or not 0 <= p.recovery <= 1 or not 0 <= p.tax <= 1:
        raise ValueError("Invalid premium, recovery or tax.")
    variance = p.volatility**2
    drift = p.rate - p.dividend - variance / 2
    root = math.sqrt(drift**2 + 2 * variance * p.rate)
    eta = (root - drift) / variance
    gamma = (root + drift) / variance
    width = p.volatility * math.sqrt(p.maturity)

    def integral(discount):
        z = math.sqrt(drift**2 + 2 * variance * discount)
        return sum(reference.cdf_laplace(eta - power, center, width) for power, center in (
            ((z - drift) / variance, -z * p.maturity),
            ((-z - drift) / variance, z * p.maturity),
        ))

    q = p.rate + p.premium
    tail = -math.expm1(-q * p.maturity)
    A = math.exp(-q * p.maturity) * integral(0.0)
    I_G = integral(q)
    Z = variance * (gamma + 1) / 2 + p.recovery * I_G / p.maturity
    a_P = (tail / eta + A) / (p.maturity * Z)
    a_C = ((1 - p.tax) / eta + (I_G - A - tail / eta) / (p.maturity * q)) / Z
    return np.array([a_C, a_P], dtype=float)


def project_debt_parameters(p, target, metric=(1.0, 1.0), floor=1e-4, guard=1e-6):
    """Metric projection of (C,P) onto a conservative admissible polyhedron.

    Kinetic, liquidity, tax and recovery parameters remain fixed. Enumerating
    at most two independent active inequalities solves this two-variable convex
    problem globally. Projection is piecewise differentiable, not globally smooth.
    """
    x0 = np.asarray(target, dtype=float)
    weights = np.asarray(metric, dtype=float)
    if x0.shape != (2,) or weights.shape != (2,) or not np.isfinite(x0).all() or not np.isfinite(weights).all() or min(weights) <= 0:
        raise ValueError("Require finite two-vectors and a positive diagonal metric.")
    if not 128 * np.finfo(float).eps < guard < 1 or not floor > 0:
        raise ValueError("Require 128*eps64<guard<1 and a positive floor.")
    coeff = boundary_coefficients(p)
    q = p.rate + p.premium
    A = np.array([
        [-1.0, 0.0], [0.0, -1.0], -coeff,
        p.recovery * coeff - np.array([0.0, 1 - guard]),
        q * p.recovery * coeff - np.array([1 - guard, 0.0]),
    ])
    b = np.array([-floor, -floor, -floor, 0.0, 0.0])
    norms = np.linalg.norm(A, axis=1)
    if np.any(norms == 0):
        raise ValueError("Degenerate constraints require a separate domain analysis.")
    A, b = A / norms[:, None], b / norms
    inverse_metric = np.diag(1 / weights)
    candidates = []
    for size in (0, 1, 2):
        for active in combinations(range(len(b)), size):
            if not active:
                x, lam, J = x0.copy(), np.empty(0), np.eye(2)
            else:
                C = A[list(active)]
                gram = C @ inverse_metric @ C.T
                if np.linalg.cond(gram) > 1e12:
                    continue
                lam = np.linalg.solve(gram, C @ x0 - b[list(active)])
                x = x0 - inverse_metric @ C.T @ lam
                J = np.eye(2) - inverse_metric @ C.T @ np.linalg.solve(gram, C)
                if size == 2:
                    x = np.linalg.solve(C, b[list(active)])
                else:
                    pivot = int(np.argmax(np.abs(C[0])))
                    other = 1 - pivot
                    x[pivot] = (b[active[0]] - C[0, other] * x[other]) / C[0, pivot]
            tolerance = 1e-10 * (1 + np.linalg.norm(x))
            if np.any(A @ x - b > tolerance) or np.any(lam < -tolerance):
                continue
            # The linear-algebra tolerance above is not a physical guard budget.
            # Reconstruct every candidate and check dimensionless slacks before
            # selecting it; a rejected approximate no-op must not hide a valid
            # boundary projection among the remaining active sets.
            candidate = replace(p, annual_coupon=float(x[0]), aggregate_face=float(x[1]))
            try:
                cell = AdmissibleRolloverCell(candidate)
            except (ValueError, OverflowError, ZeroDivisionError):
                continue
            roundoff = 64 * np.finfo(float).eps
            floors = (x[0], x[1], cell.boundary)
            floor_allowance = np.minimum(floor * 1e-6, 8 * roundoff * np.array([
                max(floor, abs(x[0])), max(floor, abs(x[1])),
                max(floor, float(np.abs(coeff) @ np.abs(x))),
            ]))
            guards = (1 - p.recovery * cell.boundary / x[1],
                      1 - q * p.recovery * cell.boundary / x[0])
            if np.any(np.asarray(floors) < floor - floor_allowance) or min(guards) < guard - roundoff:
                continue
            distance = float(np.sum(weights * (x - x0)**2) / 2)
            candidates.append((distance, x, active, lam, J))
    if not candidates:
        raise ValueError("The selected kinetic parameters have no resolved feasible projection.")
    distance, x, active, lam, J = min(candidates, key=lambda item: item[0])
    updated = replace(p, annual_coupon=float(x[0]), aggregate_face=float(x[1]))
    admitted = AdmissibleRolloverCell(updated)
    stationarity = weights * (x - x0)
    if active:
        stationarity += A[list(active)].T @ lam
    return updated, {
        "target": x0.tolist(), "projected": x.tolist(),
        "boundary_coefficients": coeff.tolist(), "active_constraints": list(active),
        "metric": weights.tolist(), "objective": distance,
        "maximum_constraint_violation": float(np.max(A @ x - b)),
        "kkt_stationarity_max_abs": float(np.max(np.abs(stationarity))),
        "minimum_active_multiplier": float(min(lam)) if len(lam) else None,
        "target_jacobian": J.tolist(), "guard": guard, "floor": floor,
        "actual_principal_guard": float(1 - p.recovery * admitted.boundary / x[1]),
        "actual_coupon_guard": float(1 - q * p.recovery * admitted.boundary / x[0]),
        "relative_guard_roundoff_allowance": float(64 * np.finfo(float).eps),
        "floor_roundoff_allowance": np.minimum(floor * 1e-6, 512 * np.finfo(float).eps * np.array([
            max(floor, abs(x[0])), max(floor, abs(x[1])),
            max(floor, float(np.abs(coeff) @ np.abs(x))),
        ])).tolist(),
        "assessment": admitted.admissibility,
    }
