# Explicit independent action-CV/logmass owner; inherited source remains byte exact.
"""Explicit sampled Hepta recurrence with caller-owned, replayable innovations.

This new CPU/float64 research profile preserves each old layer's parameters and
single-update conditional means. It changes the recurrent state distribution.
It is neither a weight/episode-schema migration nor a physical-cost gradient.
The old mean core and all frozen experiments remain unchanged.
"""

import torch
from torch.nn import functional as F

from .hepta_core import HeptaCore, STATE_FIELDS
from .sampled_hepta_torch_logmass_v4 import sample_interval
from .sampled_hepta_inference_v3 import sample_interval_forward


PROFILE = "hepta.output-portfolio.action-cv-logmass-core.v1"


class ActionCvHeptaCoreV1(HeptaCore):
    """Conditionally independent coordinate kernels; sampled events persist.

    New noise is independent across coordinates, layers and steps under the
    declared ideal random law. Supplied replay innovations must be complete and
    unchanged. Only H and reset/surviving V enter subsequent model computation;
    the auxiliary unreset hit endpoint is kept solely for auditing.

    For smooth training losses, add the appropriate detached reward-to-go times
    every returned global-H log mass. Its baseline must precede the corresponding
    layer draw. Ordinary pathwise backprop alone omits those event-score terms.
    Local scalar results do not certify full recurrent gradient variance.
    """

    def __init__(self, width, depth=1, mode="dual", boundary_mode="direct"):
        super().__init__(width, depth, mode, boundary_mode)
        self.double()
        self.sampled_profile = PROFILE

    def _validate(self, x, state, dt, generator, innovations):
        if (
            x.ndim != 2
            or x.shape[0] < 1
            or x.shape[1] != self.width
            or x.dtype != torch.float64
            or x.device.type != "cpu"
            or not bool(torch.isfinite(x).all())
        ):
            raise ValueError(
                "Sampled core requires finite nonempty CPU float64 [batch,width]"
            )
        if any(p.dtype != x.dtype or p.device != x.device for p in self.parameters()):
            raise ValueError("Sampled model precision/device differs from its input")
        duration = torch.as_tensor(dt, dtype=x.dtype, device=x.device)
        if duration.ndim == 0:
            duration = duration.expand(x.shape[0], 1)
        elif duration.shape == (x.shape[0],):
            duration = duration[:, None]
        if (
            duration.shape != (x.shape[0], 1)
            or not bool(torch.isfinite(duration).all())
            or bool((duration < 0).any())
        ):
            raise ValueError(
                "Duration must be finite nonnegative scalar/[batch]/[batch,1]"
            )
        if len(state) != self.depth:
            raise ValueError("Sampled core state depth differs")
        for record in state:
            if set(record) != set(STATE_FIELDS):
                raise ValueError("Sampled core state field set differs")
            for value in record.values():
                if (
                    value.shape != x.shape
                    or value.dtype != x.dtype
                    or value.device != x.device
                    or not bool(torch.isfinite(value).all())
                ):
                    raise ValueError(
                        "Sampled core state shape/precision/domain differs"
                    )
            if not bool(((record["event"] == 0) | (record["event"] == 1)).all()):
                raise ValueError(
                    "A fractional mean-core event is not a sampled-core checkpoint"
                )
        if innovations is None:
            if (
                not isinstance(generator, torch.Generator)
                or generator.device.type != "cpu"
            ):
                raise ValueError("A caller-owned CPU random generator is required")
        elif generator is not None or len(innovations) != self.depth:
            raise ValueError(
                "Replay needs exactly one explicit innovation record per layer and no RNG"
            )
        return duration

    def _noise(self, x, active_rows, generator, supplied):
        if supplied is None:
            gaussian, uniform = torch.zeros_like(x), torch.zeros_like(x)
            count = int(active_rows.sum())
            if count:
                gaussian[active_rows] = torch.randn(
                    (count, self.width), dtype=x.dtype, generator=generator
                )
                uniform[active_rows] = torch.rand(
                    (count, self.width), dtype=x.dtype, generator=generator
                )
        else:
            if set(supplied) != {"gaussian", "uniform"}:
                raise ValueError("Replay innovation fields differ")
            gaussian, uniform = (supplied[name] for name in ("gaussian", "uniform"))
            if any(
                value.shape != x.shape
                or value.dtype != x.dtype
                or value.device != x.device
                or value.requires_grad
                or not bool(torch.isfinite(value).all())
                for value in (gaussian, uniform)
            ):
                raise ValueError(
                    "Replay innovations must be finite detached CPU float64 [batch,width]"
                )
            if bool(((uniform < 0) | (uniform >= 1)).any()):
                raise ValueError("Replay uniforms are outside [0,1)")
            if bool((gaussian[~active_rows] != 0).any()) or bool(
                (uniform[~active_rows] != 0).any()
            ):
                raise ValueError("Execution-masked rows cannot conceal random draws")
            gaussian, uniform = gaussian.clone(), uniform.clone()
        return gaussian, uniform

    def _layer_step(self, layer, x, duration, state, gaussian, uniform):
        content, voltage = state["content"], state["voltage"]
        adaptation, previous_event = state["adaptation"], state["event"]
        signal = layer.norm(x)
        gates = layer.channel_gates(torch.cat((signal, content), dim=-1)).sigmoid()
        recovery_gate, regeneration_gate = (
            (gates, torch.zeros_like(gates))
            if self.mode == "single"
            else gates.chunk(2, dim=-1)
        )
        recovery = F.softplus(layer.raw_recovery) * recovery_gate
        regeneration = F.softplus(layer.raw_regeneration) * regeneration_gate
        drift = (
            layer.drift_bias
            + layer.drift_input(signal).tanh()
            - recovery * voltage
            + regeneration * previous_event
            - adaptation
        )
        diffusion = (F.softplus(layer.raw_diffusion) + 1e-4).expand_as(x)
        boundary = (
            F.softplus(layer.raw_boundary) + 1e-4
            if self.boundary_mode == "direct"
            else layer.fixed_boundary
        ).expand_as(x)
        horizon = duration.expand_as(x)
        active = horizon > 0
        event, probability = torch.zeros_like(x), torch.zeros_like(x)
        log_mass, next_voltage = torch.zeros_like(x), voltage.clone()
        endpoint = torch.zeros_like(x)
        transport_error = torch.zeros((*x.shape, 6), dtype=x.dtype)
        transport_method = torch.full_like(x, -2, dtype=torch.int64)
        diagnostic_saturated = torch.zeros_like(x, dtype=torch.bool)
        training_representation = torch.is_grad_enabled()
        if bool(active.any()):
            old, bar, mu, sig, dt, z, u = (
                v[active]
                for v in (
                    voltage,
                    boundary,
                    drift,
                    diffusion,
                    horizon,
                    gaussian,
                    uniform,
                )
            )
            if self.mode == "ordinary":
                # Explicit stochastic counterpart of the old sigmoid mean gate:
                # H is independent of the Gaussian endpoint given this prefix.
                logits = (dt * mu - (bar - old)) / (sig * dt.sqrt())
                p = logits.sigmoid()
                hit = u < p
                end = old + dt * mu + sig * dt.sqrt() * z
                if not bool(torch.isfinite(end).all()):
                    raise FloatingPointError("Nonfinite ordinary endpoint")
                next_voltage[active] = torch.where(hit, torch.zeros_like(end), end)
                if training_representation:
                    log_mass[active] = torch.where(
                        hit, F.logsigmoid(logits), F.logsigmoid(-logits)
                    )
                transport_method[active] = 3 if training_representation else -1
                probability[active], endpoint[active] = p.detach(), end.detach()
                diagnostic_saturated[active] = (p <= 0) | (p >= 1)
            elif not training_representation:
                sampled = sample_interval_forward(
                    old, bar, mu, sig, dt, torch.zeros_like(old), gaussian=z, uniform=u
                )
                hit = sampled.hit
                next_voltage[active], probability[active] = (
                    sampled.voltage,
                    sampled.hit_probability,
                )
                endpoint[active] = sampled.unreset_endpoint_audit_only
                diagnostic_saturated[active] = sampled.diagnostic_probability_saturated
                transport_method[active] = -1
            else:
                sampled = sample_interval(
                    old, bar, mu, sig, dt, torch.zeros_like(old), gaussian=z, uniform=u
                )
                hit = sampled.hit
                next_voltage[active], log_mass[active] = (
                    sampled.voltage,
                    sampled.log_hit_mass,
                )
                probability[active] = sampled.hit_probability
                endpoint[active] = sampled.unreset_endpoint
                transport_error[active], transport_method[active] = (
                    sampled.transport_analytic_error,
                    sampled.transport_method,
                )
            event[active] = hit.to(x.dtype)
        next_adaptation = adaptation
        if self.mode != "no_adaptation":
            next_adaptation = (
                adaptation
                * torch.exp(-F.softplus(layer.raw_adaptation_decay) * duration)
                + F.softplus(layer.raw_adaptation) * event
            )
        candidate = torch.tanh(
            layer.content_input(signal) + layer.content_state(content)
        )
        write = 1 - (1 - event) * torch.exp(
            -F.softplus(layer.raw_content_rate) * duration
        )
        next_content = (1 - write) * content + write * candidate
        following = {
            "content": torch.where(active, next_content, content),
            "voltage": next_voltage,
            "adaptation": torch.where(active, next_adaptation, adaptation),
            "event": torch.where(active, event, previous_event),
        }
        if any(not bool(torch.isfinite(v).all()) for v in following.values()):
            raise FloatingPointError("Nonfinite sampled recurrent state")
        trace = {
            "gaussian": gaussian.detach().clone(),
            "uniform": uniform.detach().clone(),
            "hit": event.detach().clone(),
            "event_probability": probability.detach().clone(),
            "unreset_endpoint_audit_only": endpoint.detach().clone(),
            "voltage": next_voltage.detach().clone(),
            "active": active.detach().clone(),
            "drift": drift.detach().clone(),
            "diffusion": diffusion.detach().clone(),
            "boundary": boundary.detach().clone(),
            "duration": horizon.detach().clone(),
            "observed_global_hit_log_mass": log_mass.detach().clone()
            if training_representation
            else None,
            "training_gradient_representation_available": training_representation,
            "diagnostic_probability_saturated": diagnostic_saturated,
            "transport_analytic_error": transport_error,
            "transport_method": transport_method,
            "roundoff_certified": False,
        }
        return (
            x + layer.output(following["content"]),
            following,
            log_mass.sum(-1) if training_representation else None,
            trace,
        )

    def step(self, x, state, dt=1.0, *, generator=None, innovations=None):
        duration = self._validate(x, state, dt, generator, innovations)
        next_states, traces, log_masses = [], [], []
        active_rows = duration[:, 0] > 0
        for index, (layer, previous) in enumerate(zip(self.layers, state, strict=True)):
            supplied = None if innovations is None else innovations[index]
            gaussian, uniform = self._noise(x, active_rows, generator, supplied)
            x, following, log_mass, trace = self._layer_step(
                layer, x, duration, previous, gaussian, uniform
            )
            next_states.append(following)
            traces.append(trace)
            log_masses.append(log_mass)
        return (
            x,
            next_states,
            {
                "profile": PROFILE,
                "kernel_log_mass": torch.stack(log_masses, -1)
                if torch.is_grad_enabled()
                else None,
                "trace": traces,
                "noise_law": "independent coordinates/layers/steps conditional on prior state",
            },
        )

    def forward(self, x, dt, state=None, *, generator=None, innovations=None):
        if x.ndim != 3 or x.shape[1] < 1 or x.shape[2] != self.width:
            raise ValueError(
                "Sampled sequence input must be [batch,nonempty_time,width]"
            )
        duration = torch.as_tensor(dt, dtype=x.dtype, device=x.device)
        if duration.ndim == 0:
            duration = duration.expand(x.shape[:2])
        elif duration.shape == (*x.shape[:2], 1):
            duration = duration.squeeze(-1)
        if duration.shape != x.shape[:2]:
            raise ValueError("Sampled sequence duration shape differs")
        if innovations is not None and len(innovations) != x.shape[1]:
            raise ValueError("Replay sequence does not cover every time step")
        if state is None:
            state = self.initial_state(x.shape[0], device=x.device, dtype=x.dtype)
        outputs, records, masses = [], [], []
        for index in range(x.shape[1]):
            result, state, aux = self.step(
                x[:, index],
                state,
                duration[:, index],
                generator=generator,
                innovations=None if innovations is None else innovations[index],
            )
            outputs.append(result)
            records.append(aux["trace"])
            masses.append(aux["kernel_log_mass"])
        return (
            torch.stack(outputs, 1),
            state,
            {
                "profile": PROFILE,
                "trace": records,
                "kernel_log_mass": torch.stack(masses, 1)
                if torch.is_grad_enabled()
                else None,
            },
        )
