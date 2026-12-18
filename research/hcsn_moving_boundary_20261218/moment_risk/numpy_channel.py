"""Scalar q>=0 risk from stopped-time moments and positive entrance transport."""

import math

import numpy as np
from moving_boundary import (
    _check_mass,
    _diffusion_scale,
    hit_and_survival,
    killed_kernel,
)
from scipy.special import ndtr
from smooth_risk import _affine_survival_slope

from .common import (
    MomentNormalization,
    MomentProfile,
    MomentRiskResult,
    fixed_scalar,
    phi_and_minus_one,
)


def _decay(profile, drift, sigma, index):
    h = profile.durations[index]
    _diffusion_scale(0.0, drift, sigma, h)
    b = (drift / sigma) ** 2 / 2.0
    decay = (b + profile.discount) * h
    if not math.isfinite(decay) or decay > profile.maximum_local_decay_r:
        raise ArithmeticError("local moment decay r exceeds the declared bound")
    return b, float(decay)


def local_moment(
    profile, index, distance, drift, sigma, *, hit=None, correction_weight_scale=1.0
):
    """Hybrid local moment. The optional scale is only for explicit fault tests."""
    x = np.asarray(distance, dtype=np.float64)
    if not np.isfinite(x).all() or np.any(x <= 0):
        raise ValueError("local moment source must be finite and positive")
    h, u, weights = profile.durations[index], profile.u[index], profile.u_weights[index]
    b, decay = _decay(profile, drift, sigma, index)
    _diffusion_scale(x, drift, sigma, h)
    tilt = drift * x / (sigma * sigma)
    if not np.isfinite(tilt).all() or np.any(abs(tilt) > profile.maximum_absolute_tilt):
        raise ArithmeticError("local moment absolute tilt exceeds the declared bound")
    flat = x * h * _affine_survival_slope(-x / h, sigma, h)
    if not np.isfinite(flat).all() or np.any(flat <= 0):
        raise ArithmeticError(
            "local Mflat is nonpositive or nonfinite; unsupported tail"
        )
    normal = np.exp(-0.5 * (x[..., None] / (sigma * u)) ** 2)
    exponent = -b * u**2
    remainder = (
        np.expm1(exponent) + np.exp(exponent) * profile.local_phi_minus_one[index]
    )
    factor = 2.0 * x / (sigma * math.sqrt(2.0 * math.pi))
    correction = factor * (normal @ (weights * remainder)) * correction_weight_scale
    q_flat = factor * (normal @ weights)
    alpha = abs(correction) / flat
    if (
        not np.isfinite(alpha).all()
        or np.any(correction > profile.mass_tolerance * flat)
        or np.any(alpha > profile.maximum_actual_correction_fraction)
    ):
        raise ArithmeticError(
            "actual hybrid correction fraction exceeds the declared bound"
        )
    kappa = (1.0 + alpha) / (1.0 - alpha)
    moment = np.exp(-tilt) * (flat + correction)
    if (
        not np.isfinite(moment).all()
        or np.any(moment <= 0)
        or not np.isfinite(kappa).all()
    ):
        raise ArithmeticError("local moment is nonpositive or nonfinite")
    if hit is None:
        hit = hit_and_survival(x, drift, sigma, h)[0]
    phi_h, _ = phi_and_minus_one(profile.discount * h)
    upper = float(h * phi_h) * hit
    residual = moment - upper
    if np.any(residual > profile.mass_tolerance * max(1.0, float(h * phi_h))):
        raise ArithmeticError("local moment exceeds its stopped-time upper bound")
    diagnostics = {
        "maximum_local_decay_r": decay,
        "maximum_absolute_tilt": float(np.max(abs(tilt))),
        "maximum_actual_correction_fraction": float(np.max(alpha)),
        "maximum_actual_cancellation_kappa": float(np.max(kappa)),
        "minimum_Qflat_over_Mflat": float(np.min(q_flat / flat)),
        "maximum_Qflat_over_Mflat": float(np.max(q_flat / flat)),
        "maximum_moment_upper_bound_residual": float(np.max(residual)),
    }
    return moment, diagnostics


def _merge_diagnostics(items):
    result = {}
    for item in items:
        for name, value in item.items():
            if name not in result:
                result[name] = value
            else:
                result[name] = (
                    min(result[name], value)
                    if name.startswith("minimum_")
                    else max(result[name], value)
                )
    return result


class MomentRiskChannel:
    """Fixed-path NumPy channel; margin changes reuse the complete normalization.

    The exact-model C1 theorem is separate from finite spatial mass defects.
    All raw probability, entrance-contact and local cancellation residuals
    are retained. Domain failures are rejected, never silently clipped.
    """

    def __init__(self, times, boundary, drift, sigma, *, discount, **profile_options):
        self.profile = MomentProfile(times, discount, **profile_options)
        if getattr(boundary, "requires_grad", False) or not np.isrealobj(boundary):
            raise ValueError("ordinary real NumPy boundary values are required")
        boundary = np.array(boundary, dtype=np.float64, copy=True)
        if (
            boundary.shape != self.profile.times.shape
            or not np.isfinite(boundary).all()
        ):
            raise ValueError("one finite boundary value per fixed time is required")
        self.drift, self.sigma = (
            fixed_scalar(drift, "drift"),
            fixed_scalar(sigma, "sigma"),
        )
        if self.sigma <= 0:
            raise ValueError("sigma must be positive")
        self.boundary = boundary
        self.rates = self.drift - np.diff(boundary) / self.profile.durations
        if not np.isfinite(self.rates).all():
            raise ArithmeticError("relative drifts are outside the finite domain")
        for array in (self.boundary, self.rates):
            array.setflags(write=False)
        segments, grid_diagnostics = [], []
        p = self.profile
        for index, (h, rate) in enumerate(zip(p.durations, self.rates, strict=True)):
            _decay(p, rate, self.sigma, index)
            if index == 0:
                segments.append(None)
                continue
            hit, survival = hit_and_survival(p.grid, rate, self.sigma, h)
            moment, diagnostics = local_moment(
                p, index, p.grid, rate, self.sigma, hit=hit
            )
            transition = (
                killed_kernel(p.grid[:, None], p.grid[None, :], rate, self.sigma, h)
                if index < len(p.durations) - 1
                else None
            )
            for array in (hit, survival, moment, transition):
                if array is not None:
                    array.setflags(write=False)
            segments.append((hit, survival, moment, transition))
            grid_diagnostics.append(diagnostics)
        self.segments = tuple(segments)
        self.grid_diagnostics = tuple(grid_diagnostics)
        self.normalization = self._normalization()

    def _normalization(self):
        p, sigma = self.profile, self.sigma
        a, h = self.rates[0], p.durations[0]
        b, _ = _decay(p, a, sigma, 0)
        factor = 2.0 / (sigma * math.sqrt(2.0 * math.pi))
        exponent = -b * p.u[0] ** 2
        g = np.exp(exponent) * p.local_phi[0]
        remainder = np.expm1(exponent) + np.exp(exponent) * p.local_phi_minus_one[0]
        first_positive = float(factor * (p.u_weights[0] @ g))
        first_hybrid = float(
            math.sqrt(2.0 * h / math.pi) / sigma + factor * (p.u_weights[0] @ remainder)
        )
        c_positive, c_hybrid = first_positive, first_hybrid
        a_terminal = float(_affine_survival_slope(a, sigma, h))
        f_entry = -a_terminal
        jumps, relative_jumps = [], []
        if len(p.durations) > 1:
            scale = _diffusion_scale(p.grid, a, sigma, h)
            z = (p.grid - a * h) / scale
            density = np.exp(
                math.log(2.0)
                + np.log(p.grid)
                - 3 * np.log(scale)
                - 0.5 * math.log(2 * math.pi)
                - 0.5 * z**2
            )
            for index in range(1, len(p.durations)):
                mass = density * p.weights
                jump = float(a_terminal - mass.sum())
                relative = abs(jump) / max(abs(a_terminal), np.finfo(float).tiny)
                if not math.isfinite(relative) or relative > p.mass_tolerance:
                    raise ArithmeticError("entry spatial mass jump is unresolved")
                jumps.append(jump)
                relative_jumps.append(relative)
                hit, survival, moment, transition = self.segments[index]
                reward = p.start_psi[index] * hit + p.start_discount[index] * moment
                contribution = float(mass @ reward)
                c_positive += contribution
                c_hybrid += contribution
                f_entry += float(mass @ hit)
                a_terminal = float(mass @ survival)
                if transition is not None:
                    density = mass @ transition
        denominator = float(p.times[-1] * a_terminal)
        if not all(
            math.isfinite(value) and value > 0
            for value in (a_terminal, c_positive, denominator)
        ):
            raise ArithmeticError("entrance normalization is nonpositive or nonfinite")
        ratio, normalized = a_terminal / c_positive, c_positive / denominator
        if (
            not math.isfinite(ratio)
            or not math.isfinite(normalized)
            or ratio <= 0
            or normalized < p.minimum_C_over_TA
        ):
            raise ArithmeticError(
                "normalization C/(T*A) is below the declared conditioning threshold"
            )
        defect = c_hybrid - c_positive
        residual = f_entry + ratio * c_hybrid
        curvature = -2.0 * ratio / sigma**2 - 2.0 * a * residual / sigma**2
        if not all(
            math.isfinite(value)
            for value in (c_hybrid, f_entry, defect, residual, curvature)
        ):
            raise ArithmeticError("entrance contact diagnostics are nonfinite")
        jump_array, relative_array = np.array(jumps), np.array(relative_jumps)
        jump_array.setflags(write=False)
        relative_array.setflags(write=False)
        return MomentNormalization(
            a_terminal,
            c_positive,
            ratio,
            normalized,
            first_positive,
            first_hybrid,
            f_entry,
            a_terminal,
            c_hybrid,
            defect,
            residual,
            curvature,
            jump_array,
            relative_array,
            True,
        )

    def evaluate(self, margin):
        x = fixed_scalar(margin, "margin")
        norm, p, sigma = self.normalization, self.profile, self.sigma
        if x <= 0:
            return MomentRiskResult(
                1.0, 1.0, 0.0, 0.0, norm, 0.0, 0.0, 0.0, {"stopped": True}
            )
        a, h = self.rates[0], p.durations[0]
        hit, survival = hit_and_survival(x, a, sigma, h)
        moment, initial_diagnostics = local_moment(p, 0, x, a, sigma, hit=hit)
        if len(p.durations) > 1:
            density = killed_kernel(x, p.grid, a, sigma, h)
            for index in range(1, len(p.durations)):
                mass = density * p.weights
                local_hit, local_survival, local_value, transition = self.segments[
                    index
                ]
                hit += float(mass @ local_hit)
                moment += float(
                    mass
                    @ (
                        p.start_psi[index] * local_hit
                        + p.start_discount[index] * local_value
                    )
                )
                survival = float(mass @ local_survival)
                if transition is not None:
                    density = mass @ transition
        missing = float(1.0 - hit - survival)
        internal = p.times[1:-1]
        means = x + self.drift * internal - (self.boundary[1:-1] - self.boundary[0])
        tail = (
            min(
                1.0,
                float(np.sum(ndtr((means - p.cutoff) / (sigma * np.sqrt(internal))))),
            )
            if len(internal)
            else 0.0
        )
        _check_mass(hit, survival, hit, missing, tail)
        if missing < -p.mass_tolerance or missing > tail + p.mass_tolerance:
            raise ArithmeticError("moment-channel probability mass is unresolved")
        phi_T, _ = phi_and_minus_one(p.discount * p.times[-1])
        upper = float(p.times[-1] * phi_T) * hit
        if (
            not math.isfinite(float(moment))
            or moment <= 0
            or moment > upper + p.mass_tolerance * max(1.0, float(p.times[-1] * phi_T))
        ):
            raise ArithmeticError("cumulative stopping moment violates its bounds")
        value = float(hit + norm.ratio * moment)
        range_residual = max(0.0, -value, value - 1.0)
        if not math.isfinite(value) or range_residual > p.mass_tolerance:
            raise ArithmeticError("moment risk left its guarded probability range")
        diagnostics = _merge_diagnostics([initial_diagnostics, *self.grid_diagnostics])
        diagnostics["stopped"] = False
        return MomentRiskResult(
            value,
            float(hit),
            float(survival),
            float(moment),
            norm,
            missing,
            tail,
            range_residual,
            diagnostics,
        )
