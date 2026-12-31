"""Target-only local inverse with a proved self-map gate and interval residuals."""
from decimal import Decimal, InvalidOperation, localcontext
import hashlib
import importlib.util
import json
import math
from numbers import Integral, Real
from pathlib import Path
import time

import mpmath as mp
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = HERE.parent / "feature_centered_inverse_20261230_r2/centered.py"
PROOF = SOURCE.parent / "RESULTS.json"
PINS = {
    SOURCE: "2b72560e5639040a0dcdc9ba9a47a60f14a3674db6fc3a213f695f6399ddd232",
    PROOF: "7c0f8c1bd612019106fc2ad21723ec2781afa869e7f922d6dd74e9a789f5f75d",
}
for path, expected in PINS.items():
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError("Frozen inverse proof source differs")
_SPEC = importlib.util.spec_from_file_location("target_inverse_fixed_observer", SOURCE)
C = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(C)
PROVED = json.loads(PROOF.read_text())
if (not PROVED["accepted"] or PROVED["selected_radius_z"] != "1e-5"
        or not all(PROVED["selected_centered_checks"].values())
        or PROVED["rational_uniform_bounds"]["q_strict_upper"] != ".5"
        or PROVED["fixed_design_sha256"] != C.PINS[C.OLD / "DESIGN.json"]):
    raise ValueError("The frozen proof does not establish the required box")
RHO, QBAR = "1e-5", ".5"
ZERO = ("0",) * 7


def real_decimal(value):
    if isinstance(value, (bool, np.bool_)) or np.iscomplexobj(value):
        raise ValueError("Real finite numeric input required")
    try:
        if isinstance(value, str):
            result = Decimal(value)
        elif isinstance(value, Decimal):
            result = value
        elif isinstance(value, Integral):
            result = Decimal(int(value))
        elif isinstance(value, Real):
            result = Decimal.from_float(float(value))
        else:
            raise ValueError("Unsupported numeric input")
    except (InvalidOperation, ValueError, TypeError, OverflowError) as error:
        raise ValueError("Real finite numeric input required") from error
    if not result.is_finite():
        raise ValueError("Real finite numeric input required")
    return str(result)


def vector(values):
    try:
        data = np.asarray(values, dtype=object)
    except (TypeError, ValueError) as error:
        raise ValueError("Expected a seven-element vector") from error
    if data.shape != (7,):
        raise ValueError("Expected a seven-element vector")
    return tuple(real_decimal(value) for value in data)


def in_box(z):
    return all(Decimal(v).copy_abs() <= Decimal(RHO) for v in z)


def norm_upper(values):
    return max(abs(value).b for value in values)


def norm_lower(values):
    return max(abs(value).a for value in values)


def simple_upper(value):
    with mp.workdps(100):
        result = float(mp.mpf(value.b))
    return math.nextafter(result, math.inf)


def encode(value):
    if hasattr(value, "_mpi_"):
        return str(value)
    if isinstance(value, dict):
        return {k: encode(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(v) for v in value]
    return value


def midpoint(values):
    with mp.workdps(100):
        return tuple(mp.nstr((mp.mpf(v.a) + mp.mpf(v.b)) / 2, 60) for v in values)


class Oracle:
    def __init__(self, maximum_calls=160, maximum_seconds=180., started=None):
        self.maximum_calls, self.maximum_seconds = maximum_calls, maximum_seconds
        self.started = time.perf_counter() if started is None else started
        self.calls = []

    def check_budget(self, *, requesting_call=False):
        if (requesting_call and len(self.calls) >= self.maximum_calls) or time.perf_counter() - self.started > self.maximum_seconds:
            raise RuntimeError("Declared point-value call/time budget exhausted")

    def observe(self, z, purpose):
        self.check_budget(requesting_call=True)
        z = vector(z)
        if not in_box(z):
            raise ValueError("Point-value queries must stay inside the proved box")
        started = time.perf_counter()
        values = C.point_observer(z)
        self.calls.append({"index": len(self.calls), "purpose": purpose,
                           "coordinates": list(z), "seconds": time.perf_counter() - started,
                           "maximum_value_interval_width": str(max((v.b - v.a).b for v in values))})
        return values


class TargetInverse:
    """Solve only the supplied observation target; no fixture or truth access."""

    def __init__(self, oracle=None):
        self.oracle = Oracle() if oracle is None else oracle
        mp.iv.dps = 80
        self.A = [[mp.iv.mpf(v) for v in row] for row in C.DESIGN["preconditioner"]]
        self.rho, self.q = mp.iv.mpf(RHO), mp.iv.mpf(QBAR)
        self.center_values = self.oracle.observe(ZERO, "shared_center")

    def residual(self, target, values):
        raw = [mp.iv.mpf(y) - value for y, value in zip(target, values)]
        transformed = [sum(a * r for a, r in zip(row, raw)) for row in self.A]
        return raw, transformed

    def admission(self, target):
        target = vector(target)
        _, residual = self.residual(target, self.center_values)
        upper, lower = norm_upper(residual), norm_lower(residual)
        sufficient = (1 - self.q) * self.rho
        impossible = (1 + self.q) * self.rho
        if upper <= sufficient.a:
            status = "admitted"
        elif lower > impossible.b:
            status = "proved_no_root_in_box"
        else:
            status = "self_map_not_verified"
        return {"status": status, "center_displacement_upper": str(upper),
                "center_displacement_lower": str(lower),
                "self_map_threshold": str(sufficient),
                "outside_image_threshold": str(impossible)}

    def solve(self, target, *, tolerance="1e-18", max_iterations=24, initial=None):
        target = vector(target)
        tolerance = real_decimal(tolerance)
        if Decimal(tolerance) <= 0:
            raise ValueError("Positive finite tolerance required")
        if isinstance(max_iterations, (bool, np.bool_)) or not isinstance(max_iterations, Integral) or not 0 <= max_iterations <= 24:
            raise ValueError("Iteration budget must be an integer from 0 to 24")
        z = ZERO if initial is None else vector(initial)
        if not in_box(z):
            raise ValueError("Initial point is outside the proved box")
        started, before = time.perf_counter(), len(self.oracle.calls)
        gate = self.admission(target)
        if gate["status"] != "admitted":
            return {"status": gate["status"], "target": list(target), "admission": gate,
                    "updates": 0, "new_oracle_calls": 0, "seconds": time.perf_counter() - started,
                    "trace": [], "one_linear_edit": None}
        values = self.center_values if all(Decimal(v) == 0 for v in z) else self.oracle.observe(z, "solver_initial")
        trace, linear = [], None
        for iteration in range(max_iterations + 1):
            self.oracle.check_budget()
            raw, residual = self.residual(target, values)
            bound = (norm_upper(residual) / (1 - self.q)).b
            row = {"iteration": iteration, "coordinates": list(z),
                   "observation_residual_upper": str(norm_upper(raw)),
                   "preconditioned_residual_enclosures": [str(v) for v in residual],
                   "root_distance_upper": str(bound), "root_distance_simple_upper": simple_upper(bound),
                   "cumulative_new_oracle_calls": len(self.oracle.calls) - before,
                   "seconds_since_solve_start": time.perf_counter() - started}
            trace.append(row)
            if iteration == 1 and initial is None:
                linear = dict(row)
            if bound <= mp.iv.mpf(tolerance).a:
                status = "converged"
                break
            if iteration == max_iterations:
                status = "iteration_budget_exhausted"
                break
            next_interval = [mp.iv.mpf(v) + r for v, r in zip(z, residual)]
            proposed = midpoint(next_interval)
            row["rounding_error_to_exact_T_upper"] = str(norm_upper(
                [mp.iv.mpf(v) - exact for v, exact in zip(proposed, next_interval)]))
            row["proposed_update_in_box"] = in_box(proposed)
            if not in_box(proposed):
                status = "rounded_iterate_outside_box"
                break
            z, values = proposed, self.oracle.observe(proposed, "solver_iteration")
        with localcontext() as context:
            context.prec = 160
            eta = [str(Decimal(c) + Decimal(s) * Decimal(v))
                   for c, s, v in zip(C.DESIGN["center"], C.DESIGN["coordinate_scales"], z)]
        theta = eta[:6] + [C.DESIGN["fixed_maturity"], C.DESIGN["fixed_coupon"], eta[6]]
        return {"status": status, "target": list(target), "admission": gate,
                "coordinates": list(z), "canonical_seven_coordinates": eta,
                "canonical_theta": theta, "root_distance_upper": str(bound),
                "root_distance_simple_upper": simple_upper(bound),
                "updates": iteration, "new_oracle_calls": len(self.oracle.calls) - before,
                "seconds": time.perf_counter() - started, "tolerance": tolerance,
                "trace": trace, "one_linear_edit": linear,
                "cost_note": "The one-step edit is the first update. Its validation query is reused by iteration. The shared center query is charged once in the global oracle log."}
