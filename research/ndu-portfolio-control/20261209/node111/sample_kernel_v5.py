"""Small-hit complement repair for the sampled Hepta interval law, research v5.

Preserve the v4 Gaussian/bridge sampling and ideal-law first derivative on its
accepted domain. When both survival subtraction terms round their complement
to one but the sum of the positive hit terms is in (2**-54, 2**-53], compute
survival from that sum and log survival via log1p. Other rejection guards and
all previously accepted floating-point paths retain v4 arithmetic.
"""

from dataclasses import dataclass
import math

import torch
from torch.autograd.function import once_differentiable

from .hepta_transport_stability_v3 import near_barrier_transport
from .sampled_hepta_kernel_v3 import Kernel


PROFILE = (
    "hepta.sampled-interval-end-reset.implicit-gradient.log-complement.research.v5"
)
RARE_HIT_MAXIMUM = 2.0**-54
DOUBLE_ROUND_HIT_MAXIMUM = 2.0**-53
PARAMETERS = ("x", "b", "mu", "sigma", "dt", "reset")
NEAR_BARRIER_SCALES = 1e-3
MAXIMUM_ANALYTIC_TRANSPORT_ERROR = 1e-9


def _cdf(value):
    return 0.5 * torch.special.erfc(-value / math.sqrt(2.0))


def _pdf(value):
    return torch.exp(-0.5 * value.square()) / math.sqrt(2 * math.pi)


def _finite(values, message):
    if any(not bool(torch.isfinite(value).all()) for value in values):
        raise FloatingPointError(message)


def _terms(x, b, mu, sigma, dt, reset):
    d, s, m = b - x, sigma * dt.sqrt(), x + mu * dt
    z, w = (mu * dt - d) / s, (-mu * dt - d) / s
    log_multiplier = 2 * mu * d / sigma.square()
    image = torch.exp(log_multiplier + torch.special.log_ndtr(w))
    hit, survival = _cdf(z) + image, _cdf(-z) - image
    _finite((d, s, m, image, hit, survival), "Saturated first-passage arithmetic")
    # Only the small-hit complement-rounding case is added to the old domain.
    # No probability is clipped and underflowed F/high-hit cancellation still fail.
    rare_complement = (survival == 1) & (hit > 0) & (hit <= RARE_HIT_MAXIMUM)
    # Each term can round away separately in the direct survival difference.
    # On the new interval 1 - hit is representable as the predecessor of 1.
    double_round = (
        (survival == 1)
        & (hit > RARE_HIT_MAXIMUM)
        & (hit <= DOUBLE_ROUND_HIT_MAXIMUM)
    )
    if bool(double_round.any()):
        survival = survival.clone()
        survival[double_round] = 1.0 - hit[double_round]
    invalid = (
        (hit <= 0)
        | (hit >= 1)
        | (survival <= 0)
        | (survival > 1)
        | ((survival == 1) & ~rare_complement)
    )
    if bool(invalid.any()):
        raise FloatingPointError(
            "First-passage probabilities outside the declared log-complement domain"
        )
    density, ss = _pdf(z), sigma.square()
    fd = -2 * density / s + 2 * mu * image / ss
    gradients = (
        -fd,
        fd,
        2 * d * image / ss,
        2 * d * density / (s * sigma) - 4 * mu * d * image / sigma.pow(3),
        d * density / (s * dt),
        torch.zeros_like(x),
    )
    _finite(gradients, "Nonfinite first-passage derivatives")
    return d, s, m, log_multiplier, hit, survival, gradients, double_round


def _survivor_transport(x, b, mu, sigma, dt, reset, endpoint):
    """Direct interior reference; near-boundary/tail arithmetic fails closed.

    These explicit conservative guards are numerical implementation limits,
    not truncation of the mathematical law or a derivative error certificate.
    A rejected draw must remain a failed/incomplete experiment, not be replaced.
    """
    d, s, m, log_multiplier, hit, survival, fgrad, _ = _terms(x, b, mu, sigma, dt, reset)
    eta = b - endpoint
    u, v = (endpoint - m) / s, (endpoint - m - 2 * d) / s
    image_y = torch.exp(log_multiplier + torch.special.log_ndtr(v))
    value = _cdf(u) - image_y
    uniform = value / survival
    killed = _pdf(u) / s * (-torch.expm1(-2 * d * eta / s.square()))
    _finite((uniform, killed), "Saturated conditional-survivor arithmetic")
    if bool(
        (
            (eta / s < 1e-5) | (uniform <= 0) | (uniform >= 1 - 1e-12) | (killed <= 0)
        ).any()
    ):
        raise FloatingPointError(
            "Survivor outside the declared direct-CDF research domain"
        )
    zeros, ones = torch.zeros_like(x), torch.ones_like(x)
    tangents = (
        (ones, -ones, zeros, -2 * mu / sigma.square()),
        (zeros, ones, zeros, 2 * mu / sigma.square()),
        (dt, zeros, zeros, 2 * d / sigma.square()),
        (zeros, zeros, dt.sqrt(), -4 * mu * d / sigma.pow(3)),
        (mu, zeros, s / (2 * dt), zeros),
        (zeros, zeros, zeros, zeros),
    )
    reflected_density = torch.exp(log_multiplier - 0.5 * v.square()) / math.sqrt(
        2 * math.pi
    )
    gradients = []
    for (dm, dd, ds, dell), fg in zip(tangents, fgrad, strict=True):
        du, dv = -dm / s - u * ds / s, -(dm + 2 * dd) / s - v * ds / s
        kg = _pdf(u) * du - image_y * dell - reflected_density * dv
        gradients.append((-uniform * fg - kg) / killed)
    _finite(gradients, "Nonfinite conditional transport derivatives")
    return gradients, uniform


class _BridgeImplicit(torch.autograd.Function):
    @staticmethod
    def forward(ctx, x, b, mu, sigma, dt, reset, gaussian, uniform):
        d, s, m, _, hit_mass, survival, fgrad, double_round = _terms(x, b, mu, sigma, dt, reset)
        endpoint = m + s * gaussian
        exponent = -2 * d * (b - endpoint).clamp_min(0) / s.square()
        bridge = torch.exp(exponent)
        _finite(
            (endpoint, bridge), "Nonfinite auxiliary endpoint or bridge probability"
        )
        hit = uniform < bridge
        voltage = torch.where(hit, reset, endpoint)
        log_mass = torch.where(hit, hit_mass.log(), survival.log())
        rare_survivor = (~hit) & (survival == 1) & (hit_mass <= RARE_HIT_MAXIMUM)
        if bool(rare_survivor.any()):
            # log1mexp(log F), on its small-F log1p branch. exp(log F) may
            # differ from F by roundoff; this is qualified, not real arithmetic.
            log_hit = hit_mass[rare_survivor].log()
            complement = torch.log1p(-torch.exp(log_hit))
            if not bool((torch.isfinite(complement) & (complement < 0)).all()):
                raise FloatingPointError(
                    "Rare-hit log complement is not finite and negative"
                )
            log_mass[rare_survivor] = complement
        repaired_survivor = (~hit) & double_round
        if bool(repaired_survivor.any()):
            log_mass[repaired_survivor] = torch.log1p(-hit_mass[repaired_survivor])
        # Full ideal-law score, including x/b/mu/sigma/dt. For rare complements
        # S rounds to 1, while log(S) remains a finite negative value above.
        score = [torch.where(hit, fg / hit_mass, -fg / survival) for fg in fgrad]
        transport = [torch.zeros_like(voltage) for _ in PARAMETERS]
        transport[-1] = hit.to(x.dtype)
        analytic_error = torch.zeros((*x.shape, 6), dtype=x.dtype)
        method = torch.zeros_like(hit, dtype=torch.int64)
        if bool((~hit).any()):
            selected = tuple(
                value[~hit] for value in (x, b, mu, sigma, dt, reset, endpoint)
            )
            sx, sb, smu, ssigma, sdt, sreset, sy = selected
            near = (sb - sy) / (ssigma * sdt.sqrt()) < NEAR_BARRIER_SCALES
            gradients = [torch.zeros_like(sy) for _ in PARAMETERS]
            errors = torch.zeros((len(sy), 6), dtype=x.dtype)
            methods = torch.zeros_like(near, dtype=torch.int64)
            if bool((~near).any()):
                direct, _ = _survivor_transport(*(value[~near] for value in selected))
                for result, derivative in zip(gradients, direct, strict=True):
                    result[~near] = derivative
            for index in near.nonzero().flatten().tolist():
                spec = Kernel(*(float(value[index]) for value in selected[:6]))
                stable = near_barrier_transport(
                    spec,
                    float(sy[index]),
                    maximum_error=MAXIMUM_ANALYTIC_TRANSPORT_ERROR,
                    max_panels=256,
                )
                for coordinate, name in enumerate(PARAMETERS):
                    gradients[coordinate][index] = stable["gradient"][name]
                    errors[index, coordinate] = stable["analytic_error_bound"][name]
                methods[index] = (
                    1 if stable["method"] == "first_order_barrier_series" else 2
                )
            for result, derivative in zip(transport, gradients, strict=True):
                result[~hit] = derivative
            analytic_error[~hit], method[~hit] = errors, methods
        _finite(
            (voltage, log_mass, *transport, *score), "Nonfinite sampled-kernel result"
        )
        ctx.save_for_backward(*transport, *score)
        ctx.mark_non_differentiable(
            hit, endpoint, bridge, analytic_error, method, hit_mass, survival
        )
        return (
            voltage,
            log_mass,
            hit,
            endpoint,
            bridge,
            analytic_error,
            method,
            hit_mass,
            survival,
        )

    @staticmethod
    @once_differentiable
    def backward(
        ctx,
        grad_voltage,
        grad_log_mass,
        _grad_hit,
        _grad_endpoint,
        _grad_bridge,
        _grad_error,
        _grad_method,
        _grad_hit_mass,
        _grad_survival,
    ):
        saved = ctx.saved_tensors
        return tuple(
            grad_voltage * path + grad_log_mass * score
            for path, score in zip(saved[:6], saved[6:], strict=True)
        ) + (None, None)


@dataclass(frozen=True)
class Sample:
    voltage: torch.Tensor
    log_hit_mass: torch.Tensor
    hit: torch.Tensor
    unreset_endpoint: torch.Tensor
    conditional_bridge_probability: torch.Tensor
    transport_analytic_error: torch.Tensor
    transport_method: torch.Tensor
    hit_probability: torch.Tensor
    survival_probability: torch.Tensor
    profile: str = PROFILE


def sample_interval(x, b, mu, sigma, dt, reset, *, gaussian, uniform):
    """Sample independent coordinates given caller-owned independent innovations.

    Inputs must be broadcastable CPU float64 tensors. The caller records its
    RNG/innovation law and uses independent coordinate Z and U when claiming
    the product kernel. Noise is not differentiated. Both hit and endpoint
    diagnostics are detached; only voltage and global hit log mass carry the
    declared distribution-gradient representation. The unreset endpoint and
    bridge probability are AUDIT-ONLY: a downstream payoff/policy must not use
    them, since the new representation preserves (H,V), not the auxiliary hit
    endpoint's parameter transport. Conditioning on that endpoint would require
    an additional, separately derived hit-conditional gradient representation.

    For a scalar smooth payoff f use f + stop_gradient(f-baseline)*sum(log_mass)
    as a gradient surrogate. Baseline must be measurable BEFORE this entire
    kernel draw. Operationally sampling Y first does not permit baseline(Y).
    This API cannot infer or prove a caller's baseline filtration.

    Near-barrier transport uses a declared bounded analytic approximation.
    Methods 0/1/2 denote direct formula / first-order series / stable integral;
    per-coordinate analytic errors exclude all float64 rounding and errors in
    input mass/derivatives. A zero value is not a machine-precision certificate.
    """
    values = (x, b, mu, sigma, dt, reset, gaussian, uniform)
    if any(
        not isinstance(value, torch.Tensor)
        or value.dtype != torch.float64
        or value.device.type != "cpu"
        for value in values
    ):
        raise ValueError("Research sampled kernel requires CPU float64 tensor inputs")
    if gaussian.requires_grad or uniform.requires_grad:
        raise ValueError("Innovations cannot carry a parameter gradient")
    _finite(values, "Nonfinite sampled-kernel input")
    values = torch.broadcast_tensors(*values)
    x, b, mu, sigma, dt, reset, gaussian, uniform = values
    if not x.numel() or bool(
        ((x >= b) | (sigma <= 0) | (dt <= 0) | (uniform < 0) | (uniform >= 1)).any()
    ):
        raise ValueError("Strict x<b, sigma>0, dt>0 and U in [0,1) required")
    return Sample(*_BridgeImplicit.apply(*values))

