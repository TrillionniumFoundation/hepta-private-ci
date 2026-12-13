"""Risk proposals for the actual spatially varying killed birth-death generator.

This module returns candidates and never writes a model. Fixed conditional drive,
first absorption from the reset law, and the named clock define the risk target.
"""
import hashlib
import json
import numpy as np


class RiskProgrammingError(ValueError):
    """A target or stored proposal fails the declared operator constraints."""


def bernoulli_derivative(z):
    """Derivative of z/expm1(z), with stable series and both exponential tails."""
    z = np.asarray(z, dtype=np.float64)
    if not np.isfinite(z).all():
        raise RiskProgrammingError("finite Peclet numbers required")
    out = np.empty_like(z)
    small, right, left = abs(z) < 1e-3, z > 60, z < -60
    x = z[small]
    out[small] = -.5 + x / 6 - x**3 / 180 + x**5 / 5040
    x = z[right]
    e = np.exp(-x)
    out[right] = e * (1 - x - e) / (1 - e)**2
    x = z[left]
    e = np.exp(x)
    out[left] = -1 / (1 - e) - x * e / (1 - e)**2
    middle = ~(small | right | left)
    x = z[middle]
    t = np.expm1(x)
    out[middle] = (t - x * (t + 1)) / t**2
    return out


def killed_generator(up, down):
    """Column-oriented active-state generator and boundary killing vector."""
    up, down = np.asarray(up, dtype=np.float64), np.asarray(down, dtype=np.float64)
    if up.ndim != 1 or down.shape != up.shape or not np.isfinite(up).all() or not np.isfinite(down).all():
        raise RiskProgrammingError("finite equal-length rate vectors required")
    if len(up) < 2 or np.any(up < 0) or np.any(down <= 0) or up[-1] != 0:
        raise RiskProgrammingError("positive death rates and a reflecting top are required")
    q = np.diag(-(up + down)) + np.diag(up[:-1], -1) + np.diag(down[1:], 1)
    absorption = np.zeros(len(up))
    absorption[0] = down[0]
    return q, absorption


class BirthDeathRiskCompiler:
    """Compile bounded controls for a fixed source model and its FP32 counterpart.

    The source model must implement the unchanged PhysicalNetwork rate function.
    Supply its explicit diffusion, top and reference constants to bind semantics.
    FP32 deployment validation uses actual stored rates with an FP64 resolvent.
    """

    def __init__(self, model64, model32, *, diffusion, top, reference, clock):
        if clock not in ("continuous_generator", "implicit_euler"):
            raise RiskProgrammingError("an explicit supported clock is required")
        if np.dtype(model64.dtype) != np.float64 or np.dtype(model32.dtype) != np.float32:
            raise RiskProgrammingError("FP64 reference and FP32 storage models required")
        if model64.arm != model32.arm or model64.arm == "tanh" or model64.dt != model32.dt:
            raise RiskProgrammingError("matching birth-death model families and clocks required")
        if not all(np.isfinite(v) for v in (diffusion, top, reference)) or diffusion <= 0 or top <= 0:
            raise RiskProgrammingError("invalid physical constants")
        self.model64, self.model32 = model64, model32
        self.diffusion, self.top, self.reference = float(diffusion), float(top), float(reference)
        self.clock = clock
        for model in (model64, model32):
            rho = np.asarray(model.geo["reset"], dtype=np.float64)
            if np.any(rho < 0) or not np.isfinite(rho).all() or abs(rho.sum() - 1) > 1e-6:
                raise RiskProgrammingError("reset masses must form a probability law")
        self.identity = self._identity()
        # Two controls identify the supplied control slope and static rate geometry.
        self.rates_and_derivatives(-1.)
        self.rates_and_derivatives(1.)

    def _identity(self):
        digest = hashlib.sha256()
        digest.update(json.dumps({"diffusion": self.diffusion, "top": self.top,
                                  "reference": self.reference, "clock": self.clock}, sort_keys=True).encode())
        for model in (self.model64, self.model32):
            digest.update(str((model.arm, model.dt, str(model.dtype))).encode())
            for name in ("x", "dx", "force", "reset"):
                value = np.asarray(model.geo[name])
                digest.update(name.encode() + str(value.shape).encode() + value.dtype.str.encode() + value.tobytes())
        return digest.hexdigest()

    def rates_and_derivatives(self, control):
        if self._identity() != self.identity:
            raise RiskProgrammingError("generator or reset law changed after compiler creation")
        if not np.isfinite(control) or not -30 <= control <= 30:
            raise RiskProgrammingError("control must lie in [-30,30]")
        up, down = (a[0].astype(np.float64) for a in self.model64.rates(np.array([control], dtype=np.float64)))
        dx = float(self.model64.geo["dx"])
        pe = (self.reference - self.diffusion / self.top * control - self.model64.geo["force"]) * dx / self.diffusion
        scale = self.diffusion / dx**2
        if (np.any(up[:-1] <= 0)
                or not np.allclose(up[:-1] - down[:-1], scale * pe[:-1], rtol=2e-12, atol=1e-11)
                or not np.allclose(np.log(up[:-1]) - np.log(down[:-1]), pe[:-1], rtol=2e-12, atol=2e-12)):
            raise RiskProgrammingError("supplied physical constants do not match the source rate function")
        dup = scale * bernoulli_derivative(-pe) * dx / self.top
        ddown = -scale * bernoulli_derivative(pe) * dx / self.top
        dup[-1] = 0.
        return up, down, dup, ddown

    def evaluate(self, control, discount, *, stored_coefficients=False):
        if not np.isfinite(discount) or discount <= 0:
            raise RiskProgrammingError("positive finite discount required")
        up, down, dup, ddown = self.rates_and_derivatives(control)
        if stored_coefficients:
            up, down = (a[0].astype(np.float64) for a in self.model32.rates(np.array([control], dtype=np.float32)))
        q, absorption = killed_generator(up, down)
        dt = float(self.model64.dt)
        z = float(np.exp(-discount * dt)) if self.clock == "implicit_euler" else 1.
        effective_discount = float(-np.expm1(-discount * dt) / dt) if self.clock == "implicit_euler" else float(discount)
        a = effective_discount * np.eye(len(up)) - q.T
        h = np.linalg.solve(a, absorption)
        rho = np.asarray((self.model32 if stored_coefficients else self.model64).geo["reset"], dtype=np.float64)
        risk = z * float(rho @ h)
        residual = float(np.max(abs(a @ h - absorption)))
        if not np.isfinite(h).all() or min(h) < -1e-11 or max(h) > 1 + 1e-11 or not 0 < risk <= 1 + 1e-6:
            raise RiskProgrammingError("resolvent violates finite first-hit probability bounds")
        if residual > 2e-10 * max(1., float(np.max(abs(absorption)))):
            raise RiskProgrammingError("resolvent residual exceeds tolerance")
        derivative = None
        if not stored_coefficients:
            dq = np.diag(-(dup + ddown)) + np.diag(dup[:-1], -1) + np.diag(ddown[1:], 1)
            da = np.zeros(len(up))
            da[0] = ddown[0]
            dh = np.linalg.solve(a, dq.T @ h + da)
            derivative = z * float(rho @ dh)
            if not np.isfinite(derivative) or derivative <= 0:
                raise RiskProgrammingError("risk derivative is not strictly positive")
        return {"control": float(control), "discount": float(discount), "risk": risk,
                "derivative": derivative, "clock": self.clock, "effective_discount": effective_discount,
                "step_discount_factor": z, "resolvent_residual": residual,
                "stored_coefficients": stored_coefficients, "coefficient_arithmetic": "float32" if stored_coefficients else "float64",
                "resolvent_arithmetic": "float64", "reset_mass_sum": float(rho.sum())}

    def compile_single(self, discount, target, *, context_without_bias=None,
                       risk_tolerance=2e-10, fp32_tolerance=2e-6):
        if not np.isfinite(target) or not 0 < target < 1:
            raise RiskProgrammingError("target must lie strictly between zero and one")
        if not all(np.isfinite(v) and v > 0 for v in (risk_tolerance, fp32_tolerance)):
            raise RiskProgrammingError("positive finite residual budgets required")
        lower, upper = self.evaluate(-30., discount), self.evaluate(30., discount)
        if not lower["risk"] <= target <= upper["risk"]:
            raise RiskProgrammingError("risk target is outside the bounded-control reachable interval")
        lo, hi, iterations = -30., 30., 0
        if target == lower["risk"]:
            hi = lo
        elif target == upper["risk"]:
            lo = hi
        else:
            while hi - lo > 1e-10:
                mid = (lo + hi) / 2
                if self.evaluate(mid, discount)["risk"] < target:
                    lo = mid
                else:
                    hi = mid
                iterations += 1
                if iterations > 64:
                    raise RiskProgrammingError("bounded root solve exhausted its iteration budget")
        control = (lo + hi) / 2
        evaluation = self.evaluate(control, discount)
        if abs(evaluation["risk"] - target) > risk_tolerance:
            raise RiskProgrammingError("FP64 proposal fails the target risk budget")
        raw = float(30 * np.arctanh(control / 30)) if abs(control) < 30 else None
        candidate_bias = None
        stored_control = float(np.float32(control))
        stored_bias = None
        if context_without_bias is not None:
            if not np.isfinite(context_without_bias) or raw is None:
                raise RiskProgrammingError("a finite context and interior control are required for a bias inverse")
            candidate_bias = raw - context_without_bias
            try:
                with np.errstate(over="raise", invalid="raise"):
                    stored_bias = np.float32(candidate_bias)
                    stored_raw = np.float32(context_without_bias) + stored_bias
                    stored_control = float(np.float32(30) * np.tanh(stored_raw / np.float32(30)))
            except FloatingPointError as error:
                raise RiskProgrammingError("reference context or bias cannot be stored in FP32") from error
        stored_evaluation = self.evaluate(stored_control, discount, stored_coefficients=True)
        stored_error = abs(stored_evaluation["risk"] - target)
        if not np.isfinite(stored_error) or stored_error > fp32_tolerance:
            raise RiskProgrammingError("stored FP32 proposal fails the risk residual budget")
        return {"generator_identity": self.identity, "clock": self.clock, "target": float(target),
                "discount": float(discount), "reachable_risks": [lower["risk"], upper["risk"]],
                "proposed_control": control, "proposed_raw_drive": raw,
                "proposed_bias_for_reference_context": candidate_bias,
                "context_without_bias": context_without_bias,
                "stored_control": stored_control, "stored_bias": float(stored_bias) if stored_bias is not None else None,
                "control_bracket": [lo, hi], "bisection_iterations": iterations,
                "reference_evaluation": evaluation, "stored_evaluation": stored_evaluation,
                "reference_residual": abs(evaluation["risk"] - target), "stored_residual": stored_error,
                "inverse_risk_sensitivity": 1 / evaluation["derivative"],
                "raw_inverse_risk_sensitivity": (1 / evaluation["derivative"] / (1 - (control / 30)**2)) if raw is not None else None,
                "risk_tolerance": risk_tolerance, "fp32_tolerance": fp32_tolerance,
                "live_model_changed": False, "closed_loop_retention_certified": False}

    def compile_pair(self, discount1, target1, discount2, target2, **options):
        if not np.isfinite(discount2) or discount2 <= discount1 or not np.isfinite(target2) or not 0 < target2 < 1:
            raise RiskProgrammingError("two ordered discounts and valid risk targets required")
        proposal = self.compile_single(discount1, target1, **options)
        second = self.evaluate(proposal["proposed_control"], discount2)
        if abs(second["risk"] - target2) > proposal["risk_tolerance"]:
            raise RiskProgrammingError("two individually specified risks do not lie on the shared-control curve")
        stored_second = self.evaluate(proposal["stored_control"], discount2, stored_coefficients=True)
        if abs(stored_second["risk"] - target2) > proposal["fp32_tolerance"]:
            raise RiskProgrammingError("stored FP32 second risk fails its budget")
        proposal.update(second_discount=float(discount2), second_target=float(target2),
                        second_reference_evaluation=second, second_stored_evaluation=stored_second,
                        second_reference_residual=abs(second["risk"] - target2),
                        second_stored_residual=abs(stored_second["risk"] - target2),
                        risk_curve_slope=second["derivative"] / proposal["reference_evaluation"]["derivative"])
        return proposal
