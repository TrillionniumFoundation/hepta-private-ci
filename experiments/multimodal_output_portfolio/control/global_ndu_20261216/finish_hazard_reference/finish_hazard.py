"""CPU/F64 policy-only conditional stop-time utility; no RNG/model/training.

Caller owns observation causality: features cannot include target/future outputs.
Only eta=0 or eta=3, fixed center=0, Q in [0,1], total fee<=1 are supported.
"""
import math

import torch

from .finish_budget import checked_topology, fee_vector

LOGIT_BOUND = 1.5
RISK_ETA = {"neutral": 0.0, "eta3": 3.0}


def _tensor(value, name, ndim, detached=False):
    if not isinstance(value, torch.Tensor):
        raise TypeError(f"{name} must be a torch.Tensor")
    if (value.device.type != "cpu" or value.dtype != torch.float64
            or value.ndim != ndim):
        raise ValueError(f"{name} must be CPU F64 with rank {ndim}")
    if detached and value.requires_grad:
        raise ValueError(f"{name} must be detached in this policy-only reference")
    if not torch.isfinite(value).all():
        raise ValueError(f"{name} must be finite")
    return value


def observed_logits(theta, observed_prefix_features, topology):
    """Actions are [FINISH, CONTINUE]; all parameters are supplied explicitly."""
    checked_topology(topology)
    x = _tensor(observed_prefix_features, "observed_prefix_features", 3, True)
    theta = _tensor(theta, "theta", 1)
    worlds, steps, width = x.shape
    if worlds < 1 or width < 1 or steps != topology.decisions:
        raise ValueError("features must be [positive worlds, decisions, width]")
    if theta.numel() != 2 * (width + 1):
        raise ValueError("theta must contain 2*width weights then 2 biases")
    weights = theta[:2 * width].reshape(2, width)
    biases = theta[2 * width:]
    linear = x @ weights.T + biases
    if not torch.isfinite(linear).all():
        raise ValueError("controller linear output overflow")
    return LOGIT_BOUND * torch.tanh(linear)


def stop_distribution(logits, topology):
    """Return world x terminal-position masses; last position is forced."""
    checked_topology(topology)
    logits = _tensor(logits, "logits", 3)
    worlds, steps, actions = logits.shape
    if worlds < 1 or steps != topology.decisions or actions != 2:
        raise ValueError("logits must be [positive worlds, decisions, 2]")
    if (logits.abs() > LOGIT_BOUND).any():
        raise ValueError("logits exceed the declared bound")
    probabilities = torch.softmax(logits, dim=-1)
    continuation = probabilities[..., 1]
    survival = torch.cat((
        torch.ones((worlds, 1), dtype=torch.float64),
        torch.cumprod(continuation, dim=1)), dim=1)
    masses = torch.cat((
        survival[:, :-1] * probabilities[..., 0],
        survival[:, -1:]), dim=1)
    # Do not renormalize away a bookkeeping or numerical failure.
    error = (masses.sum(dim=1) - 1).abs().max()
    if not torch.isfinite(masses).all() or error.item() > 1e-12:
        raise ValueError("terminal mass normalization failed")
    return masses


def conditional_policy_value(logits, terminal_quality, topology, fees,
                             risk_profile):
    """Differentiate only the conditional action law; world bank is fixed.

    Returns root mean utility across the supplied worlds, not mean conditional
    CE. Planned deployment counters are never labeled actual measured calls.
    """
    checked_topology(topology)
    if type(risk_profile) is not str or risk_profile not in RISK_ETA:
        raise ValueError("risk_profile must be exactly neutral or eta3")
    quality = _tensor(terminal_quality, "terminal_quality", 2, True)
    masses = stop_distribution(logits, topology)
    if quality.shape != masses.shape:
        raise ValueError("quality must have one entry for every terminal position")
    if ((quality < 0) | (quality > 1)).any():
        raise ValueError("external quality must lie in [0,1]")
    exact_fees = fee_vector(topology, fees)
    float_fees = [float(value) for value in exact_fees]
    if any(value and float(value) == 0 for value in exact_fees):
        raise ValueError("positive fee underflowed in F64")
    if not all(math.isfinite(value) for value in float_fees):
        raise ValueError("fee conversion is nonfinite")
    fee_tensor = torch.tensor(float_fees, dtype=torch.float64)
    rewards = quality - fee_tensor
    eta = RISK_ETA[risk_profile]
    utility = rewards if eta == 0 else -torch.expm1(-eta * rewards) / eta
    if not torch.isfinite(utility).all():
        raise ValueError("nonfinite bounded utility")
    values = (masses * utility).sum(dim=1)
    counters = {}
    for name in ("planned_spent", "planned_remaining", "planned_policy_calls",
                 "planned_field_queries", "planned_backbone_nfe"):
        numbers = torch.tensor([getattr(row, name) for row in topology.terminals],
                               dtype=torch.float64)
        counters[name] = (masses * numbers).sum(dim=1)
    return {
        "root_mean_utility": values.mean(),
        "per_world_conditional_utility": values,
        "terminal_probability": masses,
        "terminal_reward": rewards,
        "terminal_utility": utility,
        "exact_terminal_fees": tuple(str(value) for value in exact_fees),
        "expected_planned_counters_per_world": counters,
        "risk_profile": risk_profile,
        "eta": eta,
        "root_center": 0,
        "action_expectation_marginalized": True,
        "world_population_expectation_exact": False,
        "actual_backbone_calls": 0,
        "scientific_quality_validated": False,
    }
