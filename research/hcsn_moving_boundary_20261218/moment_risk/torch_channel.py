"""CPU FP64 batched moment risk; the complete entrance normalization differentiates."""

import math

import numpy as np
import torch
from torch_boundary import _diffusion_scale, hit_and_survival, killed_kernel
from torch_smooth_risk import _affine_survival_slope

from .common import (
    MomentNormalization,
    MomentProfile,
    MomentRiskResult,
    phi_and_minus_one,
)


class TorchMomentRiskChannel(torch.nn.Module):
    """q>=0 fixed-profile research operator, not a finite-grid exact-C1 claim.

    Inputs use absolute initial/boundary coordinates. Only CPU FP64 physical
    tensors are accepted. Stopped rows skip future normalization and return
    explicit zero sentinels with evaluated=False. Value gradients there are
    zero; right contact values/derivatives are qualified separately.
    """

    def __init__(self, times, *, discount, **profile_options):
        super().__init__()
        self.profile = MomentProfile(times, discount, **profile_options)
        self._fixed_buffer_names = (
            "times",
            "durations",
            "grid",
            "weights",
            "u",
            "u_weights",
            "local_phi",
            "local_phi_minus_one",
            "start_psi",
            "start_discount",
        )
        for name in self._fixed_buffer_names:
            self.register_buffer(
                name, torch.tensor(getattr(self.profile, name), dtype=torch.float64)
            )

    def get_extra_state(self):
        """A checkpoint is usable only with the same fixed mathematical profile."""
        return {
            "schema": "hepta.moment-risk.fixed-profile.v1",
            "times": self.profile.times.tolist(),
            **{
                name: getattr(self.profile, name)
                for name in (
                    "discount",
                    "nodes",
                    "time_nodes",
                    "cutoff",
                    "mass_tolerance",
                    "minimum_C_over_TA",
                    "maximum_local_decay_r",
                    "maximum_absolute_tilt",
                    "maximum_actual_correction_fraction",
                )
            },
        }

    def set_extra_state(self, state):
        if state != self.get_extra_state():
            raise ValueError("checkpoint requires the identical fixed moment profile")

    def load_state_dict(self, state_dict, strict=True, assign=False):
        # Reject a foreign profile before Module can copy any of its buffers.
        self.set_extra_state(state_dict.get("_extra_state"))
        result = super().load_state_dict(state_dict, strict=strict, assign=assign)
        self._validate_fixed_buffers()
        return result

    def _load_from_state_dict(
        self,
        state_dict,
        prefix,
        local_metadata,
        strict,
        missing_keys,
        unexpected_keys,
        error_msgs,
    ):
        # Parent Module recursion reaches this hook, not load_state_dict.
        # Validate this child's complete fixed state before any child copy.
        # This is not a transaction over other modules in the parent.
        self.set_extra_state(state_dict.get(prefix + "_extra_state"))
        for name in self._fixed_buffer_names:
            value = state_dict.get(prefix + name)
            if (
                not isinstance(value, torch.Tensor)
                or value.dtype != torch.float64
                or value.device.type != "cpu"
                or value.requires_grad
                or not np.array_equal(
                    value.detach().numpy(), getattr(self.profile, name)
                )
            ):
                raise ValueError(
                    f"incoming fixed profile buffer {prefix + name} differs"
                )
        super()._load_from_state_dict(
            state_dict,
            prefix,
            local_metadata,
            strict,
            missing_keys,
            unexpected_keys,
            error_msgs,
        )

    def _validate_fixed_buffers(self):
        for name in self._fixed_buffer_names:
            value = getattr(self, name)
            if (
                not isinstance(value, torch.Tensor)
                or value.dtype != torch.float64
                or value.device.type != "cpu"
                or value.requires_grad
                or not np.array_equal(
                    value.detach().numpy(), getattr(self.profile, name)
                )
            ):
                raise ValueError(
                    f"fixed profile buffer {name} was changed or made trainable"
                )

    def _inputs(self, boundary, initial, drift, sigma):
        self._validate_fixed_buffers()
        if (
            not isinstance(boundary, torch.Tensor)
            or boundary.ndim < 1
            or boundary.shape[-1] != len(self.profile.times)
            or boundary.dtype != torch.float64
            or boundary.device.type != "cpu"
            or self.grid.dtype != torch.float64
            or self.grid.device.type != "cpu"
        ):
            raise ValueError(
                "CPU FP64 boundary and profile with one value per knot required"
            )
        physical = []
        for value in (initial, drift, sigma):
            if isinstance(value, torch.Tensor) and (
                value.dtype != torch.float64 or value.device.type != "cpu"
            ):
                raise ValueError("physical tensors must use CPU FP64")
            physical.append(torch.as_tensor(value, dtype=torch.float64, device="cpu"))
        b0, initial, drift, sigma = torch.broadcast_tensors(boundary[..., 0], *physical)
        boundary = boundary + torch.zeros_like(b0)[..., None]
        if (
            not torch.isfinite(boundary).all()
            or any(not torch.isfinite(value).all() for value in (initial, drift, sigma))
            or not torch.all(sigma > 0)
            or not torch.isfinite(initial - b0).all()
        ):
            raise ValueError("finite inputs and positive sigma are required")
        return boundary, initial, drift, sigma

    def _decay(self, drift, sigma, index):
        h = self.durations[index]
        _diffusion_scale(torch.zeros_like(drift), drift, sigma, h)
        b = (drift / sigma).square() / 2.0
        decay = (b + self.profile.discount) * h
        if not torch.isfinite(decay).all() or torch.any(
            decay > self.profile.maximum_local_decay_r
        ):
            raise ArithmeticError("local moment decay r exceeds the declared bound")
        return b, decay

    def _local_moment(
        self, index, distance, drift, sigma, *, hit=None, correction_weight_scale=1.0
    ):
        x, drift, sigma = torch.broadcast_tensors(distance, drift, sigma)
        if not torch.isfinite(x).all() or torch.any(x <= 0):
            raise ValueError("local moment source must be finite and positive")
        h, u, weights = self.durations[index], self.u[index], self.u_weights[index]
        b, decay = self._decay(drift, sigma, index)
        _diffusion_scale(x, drift, sigma, h)
        tilt = drift * x / sigma.square()
        if not torch.isfinite(tilt).all() or torch.any(
            tilt.abs() > self.profile.maximum_absolute_tilt
        ):
            raise ArithmeticError(
                "local moment absolute tilt exceeds the declared bound"
            )
        flat = x * h * _affine_survival_slope(-x / h, sigma, h)
        if not torch.isfinite(flat).all() or torch.any(flat <= 0):
            raise ArithmeticError(
                "local Mflat is nonpositive or nonfinite; unsupported tail"
            )
        normal = torch.exp(-0.5 * (x[..., None] / (sigma[..., None] * u)).square())
        exponent = -b[..., None] * u.square()
        remainder = (
            torch.expm1(exponent)
            + torch.exp(exponent) * self.local_phi_minus_one[index]
        )
        factor = 2.0 * x / (sigma * math.sqrt(2.0 * math.pi))
        correction = (
            factor
            * (normal * remainder * weights).sum(dim=-1)
            * correction_weight_scale
        )
        q_flat = factor * (normal * weights).sum(dim=-1)
        alpha = correction.abs() / flat
        if (
            not torch.isfinite(alpha).all()
            or torch.any(correction > self.profile.mass_tolerance * flat)
            or torch.any(alpha > self.profile.maximum_actual_correction_fraction)
        ):
            raise ArithmeticError(
                "actual hybrid correction fraction exceeds the declared bound"
            )
        kappa = (1.0 + alpha) / (1.0 - alpha)
        moment = torch.exp(-tilt) * (flat + correction)
        if (
            not torch.isfinite(moment).all()
            or torch.any(moment <= 0)
            or not torch.isfinite(kappa).all()
        ):
            raise ArithmeticError("local moment is nonpositive or nonfinite")
        if hit is None:
            hit = hit_and_survival(x, drift, sigma, h)[0]
        phi_h, _ = phi_and_minus_one(
            self.profile.discount * self.profile.durations[index]
        )
        psi_h = float(self.profile.durations[index] * phi_h)
        residual = moment - psi_h * hit
        if torch.any(residual > self.profile.mass_tolerance * max(1.0, psi_h)):
            raise ArithmeticError("local moment exceeds its stopped-time upper bound")
        return moment, {
            "maximum_local_decay_r": decay,
            "maximum_absolute_tilt": tilt.abs(),
            "maximum_actual_correction_fraction": alpha,
            "maximum_actual_cancellation_kappa": kappa,
            "minimum_Qflat_over_Mflat": q_flat / flat,
            "maximum_Qflat_over_Mflat": q_flat / flat,
            "maximum_moment_upper_bound_residual": residual,
        }

    def _normalization(self, boundary, drift, sigma):
        rates = drift[:, None] - boundary.diff(dim=-1) / self.durations
        if not torch.isfinite(rates).all():
            raise ArithmeticError("relative drifts are outside the finite domain")
        a, h = rates[:, 0], self.durations[0]
        b, _ = self._decay(a, sigma, 0)
        factor = 2.0 / (sigma * math.sqrt(2.0 * math.pi))
        exponent = -b[:, None] * self.u[0].square()
        g = torch.exp(exponent) * self.local_phi[0]
        remainder = (
            torch.expm1(exponent) + torch.exp(exponent) * self.local_phi_minus_one[0]
        )
        first_positive = factor * (self.u_weights[0] * g).sum(dim=-1)
        first_hybrid = torch.sqrt(2.0 * h / math.pi) / sigma + factor * (
            self.u_weights[0] * remainder
        ).sum(dim=-1)
        c_positive, c_hybrid = first_positive, first_hybrid
        a_terminal = _affine_survival_slope(a, sigma, h)
        f_entry = -a_terminal
        jumps, relative_jumps, cache, diagnostics = [], [], [None], []
        if len(self.durations) > 1:
            scale = _diffusion_scale(self.grid, a[:, None], sigma[:, None], h)
            z = (self.grid - a[:, None] * h) / scale
            density = torch.exp(
                math.log(2.0)
                + self.grid.log()
                - 3.0 * scale.log()
                - 0.5 * math.log(2.0 * math.pi)
                - 0.5 * z.square()
            )
            for index in range(1, len(self.durations)):
                rate, duration = rates[:, index], self.durations[index]
                mass = density * self.weights
                jump = a_terminal - mass.sum(dim=-1)
                relative = jump.abs() / a_terminal.abs().clamp_min(
                    torch.finfo(torch.float64).tiny
                )
                if not torch.isfinite(relative).all() or torch.any(
                    relative > self.profile.mass_tolerance
                ):
                    raise ArithmeticError("entry spatial mass jump is unresolved")
                jumps.append(jump)
                relative_jumps.append(relative)
                hit, survival = hit_and_survival(
                    self.grid, rate[:, None], sigma[:, None], duration
                )
                moment, local = self._local_moment(
                    index, self.grid, rate[:, None], sigma[:, None], hit=hit
                )
                diagnostics.append(
                    {
                        name: value.amin(dim=-1)
                        if name.startswith("minimum_")
                        else value.amax(dim=-1)
                        for name, value in local.items()
                    }
                )
                reward = (
                    self.start_psi[index] * hit + self.start_discount[index] * moment
                )
                contribution = (mass * reward).sum(dim=-1)
                c_positive = c_positive + contribution
                c_hybrid = c_hybrid + contribution
                f_entry = f_entry + (mass * hit).sum(dim=-1)
                a_terminal = (mass * survival).sum(dim=-1)
                transition = None
                if index < len(self.durations) - 1:
                    transition = killed_kernel(
                        self.grid[:, None],
                        self.grid[None, :],
                        rate[:, None, None],
                        sigma[:, None, None],
                        duration,
                    )
                    density = torch.matmul(mass.unsqueeze(-2), transition).squeeze(-2)
                cache.append((hit, survival, moment, transition))
        denominator = self.times[-1] * a_terminal
        if any(
            not torch.isfinite(value).all() or torch.any(value <= 0)
            for value in (a_terminal, c_positive, denominator)
        ):
            raise ArithmeticError("entrance normalization is nonpositive or nonfinite")
        ratio, normalized = a_terminal / c_positive, c_positive / denominator
        if (
            not torch.isfinite(ratio).all()
            or not torch.isfinite(normalized).all()
            or torch.any(ratio <= 0)
            or torch.any(normalized < self.profile.minimum_C_over_TA)
        ):
            raise ArithmeticError(
                "normalization C/(T*A) is below the declared conditioning threshold"
            )
        defect = c_hybrid - c_positive
        residual = f_entry + ratio * c_hybrid
        curvature = -2.0 * ratio / sigma.square() - 2.0 * a * residual / sigma.square()
        if any(
            not torch.isfinite(value).all()
            for value in (c_hybrid, f_entry, defect, residual, curvature)
        ):
            raise ArithmeticError("entrance contact diagnostics are nonfinite")
        empty = a_terminal[:, None] * torch.empty(
            (len(a_terminal), 0), dtype=torch.float64
        )
        norm = MomentNormalization(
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
            torch.stack(jumps, dim=-1) if jumps else empty,
            torch.stack(relative_jumps, dim=-1) if relative_jumps else empty,
            torch.ones_like(a_terminal, dtype=torch.bool),
        )
        return norm, rates, cache, diagnostics

    def normalization(self, boundary, drift, sigma):
        boundary, initial, drift, sigma = self._inputs(
            boundary, boundary[..., 0], drift, sigma
        )
        shape = initial.shape
        norm, _, _, _ = self._normalization(
            boundary.reshape(-1, len(self.times)), drift.reshape(-1), sigma.reshape(-1)
        )
        values = [
            getattr(norm, name).reshape(shape + getattr(norm, name).shape[1:])
            for name in MomentNormalization.__dataclass_fields__
        ]
        return MomentNormalization(*values)

    def evaluate(self, boundary, initial, drift, sigma):
        boundary, initial, drift, sigma = self._inputs(boundary, initial, drift, sigma)
        shape = initial.shape
        stopped = initial <= boundary[..., 0]
        zero = (boundary[..., 0] * 0 + initial * 0 + drift * 0 + sigma * 0).reshape(-1)
        indices = torch.nonzero(~stopped.reshape(-1), as_tuple=False).flatten()

        def scatter(value, fill=0.0):
            tail_shape = value.shape[1:]
            base = (
                (zero + fill)
                .reshape((-1,) + (1,) * len(tail_shape))
                .expand((zero.numel(),) + tail_shape)
                .clone()
            )
            return base.index_copy(0, indices, value).reshape(shape + tail_shape)

        if indices.numel() == 0:
            scalars = [zero.reshape(shape)] * 12
            empty = zero.reshape(shape + (1,)).expand(
                shape + (len(self.durations) - 1,)
            )
            norm = MomentNormalization(*scalars, empty, empty, ~stopped)
            one, null = zero.reshape(shape) + 1.0, zero.reshape(shape)
            return MomentRiskResult(
                one, one, null, null, norm, null, null, null, {"evaluated": ~stopped}
            )
        b = boundary.reshape(-1, len(self.times))[indices]
        mu, sd = drift.reshape(-1)[indices], sigma.reshape(-1)[indices]
        x = initial.reshape(-1)[indices] - b[:, 0]
        norm, rates, cache, grid_diagnostics = self._normalization(b, mu, sd)
        rate, h = rates[:, 0], self.durations[0]
        hit, survival = hit_and_survival(x, rate, sd, h)
        moment, diagnostics = self._local_moment(0, x, rate, sd, hit=hit)
        if len(self.durations) > 1:
            density = killed_kernel(
                x[:, None], self.grid, rate[:, None], sd[:, None], h
            )
            for index in range(1, len(self.durations)):
                mass = density * self.weights
                local_hit, local_survival, local_value, transition = cache[index]
                hit = hit + (mass * local_hit).sum(dim=-1)
                moment = moment + (
                    mass
                    * (
                        self.start_psi[index] * local_hit
                        + self.start_discount[index] * local_value
                    )
                ).sum(dim=-1)
                survival = (mass * local_survival).sum(dim=-1)
                if transition is not None:
                    density = torch.matmul(mass.unsqueeze(-2), transition).squeeze(-2)
        missing = 1.0 - hit - survival
        if len(self.durations) > 1:
            internal = self.times[1:-1]
            means = x[:, None] + mu[:, None] * internal - (b[:, 1:-1] - b[:, :1])
            tail_argument = (means - self.profile.cutoff) / (
                sd[:, None] * internal.sqrt()
            )
            tail = (
                (0.5 * torch.erfc(-tail_argument / math.sqrt(2.0)))
                .sum(dim=-1)
                .clamp_max(1.0)
            )
        else:
            tail = x * 0
        tolerance = min(1e-8, self.profile.mass_tolerance)
        if (
            any(
                not torch.isfinite(value).all()
                for value in (hit, survival, missing, tail)
            )
            or torch.any(hit < -1e-12)
            or torch.any(survival < -1e-12)
            or torch.any(hit > 1 + 1e-10)
            or torch.any(survival > 1 + 1e-10)
            or torch.any(missing < -tolerance)
            or torch.any(missing > tail + tolerance)
        ):
            raise ArithmeticError("moment-channel probability mass is unresolved")
        phi_T, _ = phi_and_minus_one(self.profile.discount * self.profile.times[-1])
        psi_T = float(self.profile.times[-1] * phi_T)
        if (
            not torch.isfinite(moment).all()
            or torch.any(moment <= 0)
            or torch.any(
                moment > psi_T * hit + self.profile.mass_tolerance * max(1.0, psi_T)
            )
        ):
            raise ArithmeticError("cumulative stopping moment violates its bounds")
        value = hit + norm.ratio * moment
        range_residual = torch.maximum(
            torch.maximum(-value, value - 1.0), torch.zeros_like(value)
        )
        if not torch.isfinite(value).all() or torch.any(
            range_residual > self.profile.mass_tolerance
        ):
            raise ArithmeticError("moment risk left its guarded probability range")
        for local in grid_diagnostics:
            for name, quantity in local.items():
                diagnostics[name] = (
                    torch.minimum(diagnostics[name], quantity)
                    if name.startswith("minimum_")
                    else torch.maximum(diagnostics[name], quantity)
                )
        norm_values = [
            scatter(getattr(norm, name))
            for name in list(MomentNormalization.__dataclass_fields__)[:-1]
        ]
        scattered_norm = MomentNormalization(*norm_values, ~stopped)
        diagnostics = {
            name: scatter(quantity) for name, quantity in diagnostics.items()
        }
        diagnostics["evaluated"] = ~stopped
        return MomentRiskResult(
            scatter(value, 1.0),
            scatter(hit, 1.0),
            scatter(survival),
            scatter(moment),
            scattered_norm,
            scatter(missing),
            scatter(tail),
            scatter(range_residual),
            diagnostics,
        )

    def forward(self, boundary, initial, drift, sigma):
        return self.evaluate(boundary, initial, drift, sigma).value
