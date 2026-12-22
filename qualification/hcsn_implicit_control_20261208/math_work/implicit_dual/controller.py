"""Implicit local dual-value control with a global analytic contraction bound.

The old C/J value implementation is byte-pinned, not rewritten. C/J price the
actual finite reset/age process under the solved, locally frozen control. They
are not the total future values of a changing nonlinear network policy.
"""
from pathlib import Path
import hashlib
import importlib.util
import json

import numpy as np
from scipy.optimize import brentq


HERE = Path(__file__).resolve().parent
manifest = json.loads((HERE / "UPSTREAM_MANIFEST.json").read_text())
for item in manifest["files"]:
    if hashlib.sha256((HERE / item["local_path"]).read_bytes()).hexdigest() != item["sha256"]:
        raise RuntimeError("Upstream byte identity changed: " + item["local_path"])
spec = importlib.util.spec_from_file_location("_implicit_dual_pinned_price", HERE / "upstream/reset_value_operators/operators.py")
PRICES = importlib.util.module_from_spec(spec)
spec.loader.exec_module(PRICES)


class Controller:
    """Unique bounded scalar control driven by its own reset-consistent values.

    u = limit * tanh((drive + gains @ [rho Cbar(u), rho Jbar(u)]) / limit).

    Gain acceptance uses a global analytic bound, never a sampled derivative.
    The derivative arrays returned by solve include the implicit dependence on
    u. State derivatives act on simplex-tangent perturbations when used for
    probability laws. They also have a well-defined ambient extension.
    """

    def __init__(self, discount=.3, dt=.025, limit=30., budget=.8):
        if not np.isfinite([discount, dt, limit, budget]).all():
            raise ValueError("Finite configuration required")
        if discount <= 0 or limit <= 0 or not 0 < budget < 1:
            raise ValueError("Positive discount/limit and 0 < budget < 1 required")
        self.discount, self.dt, self.limit, self.budget = map(float, (discount, dt, limit, budget))
        base = PRICES.BASE.Network("moving_boundary", dt, PRICES.SOURCE / "geometry.npz")
        self.grid, self.age = PRICES.BASE.GRID, base.age
        self.states = self.grid + self.age
        self.z = float(np.exp(-discount * dt))
        self.one_minus_z = float(-np.expm1(-discount * dt))
        if self.z <= 0 or self.one_minus_z <= 0:
            raise ValueError("Discount is outside representable normalization domain")
        self.reward_max = float(np.max(base.geo["reward"][:, 0]))
        if not self.reward_max > 0:
            raise ValueError("Strictly positive maximum call reward required")
        self.dx = float(base.geo["dx"])
        self.beta = float(PRICES.BASE.BETA)
        self.kernel_derivative_bound = 2 * dt * self.beta / self.dx
        self.value_derivative_bounds = np.array([
            self.z * self.kernel_derivative_bound / self.one_minus_z,
            self.kernel_derivative_bound / self.one_minus_z,
        ])
        self.value_scales = np.array([
            self.one_minus_z / (dt * self.reward_max),
            self.one_minus_z / self.z,
        ])
        self.reset_law = np.r_[base.geo["reset"], np.zeros(self.age)]

    def _law(self, law):
        law = np.asarray(law, dtype=float)
        if (law.shape != (self.states,) or not np.isfinite(law).all()
                or np.any(law < 0) or abs(law.sum() - 1) > 2e-13):
            raise ValueError("A nonnegative, unit-mass complete active/age law is required")
        return law

    def _gains(self, gains):
        gains = np.asarray(gains, dtype=float)
        if gains.shape != (2,) or not np.isfinite(gains).all():
            raise ValueError("Two finite gains required")
        actual_bound = float(np.abs(gains) @ self.value_derivative_bounds)
        if actual_bound > self.budget or actual_bound >= 1:
            raise ValueError("Dual gains exceed the global analytic contraction budget")
        return gains, actual_bound

    def gains_from_raw(self, raw):
        """Smooth gain coordinates strictly inside the global safe diamond."""
        raw = np.asarray(raw, dtype=float)
        if raw.shape != (2,) or not np.isfinite(raw).all():
            raise ValueError("Two finite raw gains required")
        t = np.tanh(raw)
        scale = self.budget / (2 * self.value_derivative_bounds)
        return scale * t, scale * (1 - t * t)

    def fields(self, control):
        if not np.isfinite(control) or abs(control) > self.limit:
            raise ValueError("Control leaves its declared compact domain")
        priced = PRICES.price(float(control), self.discount, self.dt)
        values = np.column_stack((priced["call"], priced["event"])) * self.value_scales
        derivatives = np.column_stack((priced["call_control_derivative"], priced["event_control_derivative"])) * self.value_scales
        return values, derivatives

    def solve(self, drive, law, gains):
        """Solve once and differentiate the equation, not the root iterations."""
        if not np.isfinite(drive):
            raise ValueError("Finite external drive required")
        law = self._law(law)
        gains, bound = self._gains(gains)
        count = 0

        def residual(u):
            nonlocal count
            count += 1
            values, _ = self.fields(u)
            argument = float(drive + gains @ (law @ values)) / self.limit
            return float(u - self.limit * np.tanh(argument))

        u = float(brentq(residual, -self.limit, self.limit,
                         xtol=2e-13, rtol=4*np.finfo(float).eps))
        values, field_u = self.fields(u)
        observable = law @ values
        observable_u = law @ field_u
        tangent = float(np.tanh((drive + gains @ observable) / self.limit))
        saturation_derivative = 1 - tangent * tangent
        feedback_derivative = float(saturation_derivative * (gains @ observable_u))
        denominator = 1 - feedback_derivative
        if denominator < 1 - bound - 1e-12:
            raise ArithmeticError("Computed derivative contradicts the analytic domain bound")
        common = saturation_derivative / denominator
        du_drive = common
        du_gains = common * observable
        du_law = common * (values @ gains)
        res = float(u - self.limit * tangent)
        return {
            "control": u, "observables": observable,
            "value_fields": values, "field_control_derivatives": field_u,
            "control_drive_derivative": du_drive,
            "control_gain_derivatives": du_gains,
            "control_law_derivative": du_law,
            "observable_drive_derivatives": observable_u * du_drive,
            "observable_gain_jacobian": np.outer(observable_u, du_gains),
            "observable_law_jacobian": values.T + np.outer(observable_u, du_law),
            "fixed_point_derivative": feedback_derivative,
            "implicit_denominator": denominator,
            "contraction_bound": bound,
            "residual": res,
            "control_error_bound": abs(res) / (1 - bound),
            "root_price_evaluations": count,
        }

    def solve_raw(self, drive, law, raw_gains):
        gains, gain_derivatives = self.gains_from_raw(raw_gains)
        result = self.solve(drive, law, gains)
        result["gains"] = gains
        result["control_raw_gain_derivatives"] = result["control_gain_derivatives"] * gain_derivatives
        result["observable_raw_gain_jacobian"] = result["observable_gain_jacobian"] * gain_derivatives[None, :]
        return result
