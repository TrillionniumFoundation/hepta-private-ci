"""One fresh-batch policy-only proposal for the declared terminal-entropic task.

No collection, target creation, model loading, RNG, optimization loop or acceptance
test is supplied here. The caller supplies actual on-policy emission records and
a fixed external scorer. Only theta[42:127] is trainable; the other 62 coordinates
remain identical. The returned candidate does not replace the incumbent.
"""

from dataclasses import dataclass
import math

import torch

from ..trajectory_partition.partition_utility import entropic_partition_utility


PARTITION_UTILITY_BLOB = "a30362c156377ba8538e813210a15735d5bf9fc8"
ACTOR_LAYOUT_BLOB = "39a098712a83959c9484a92588299a60b7d1aa37"
MODES = ("fixed_prompt", "joint_root", "average_conditional_ce")


@dataclass
class PolicyBatch:
    """Rectangular [prompt, replica] batch from one frozen behavior policy.

    emissions are actual outputs, detached at fixed observed histories.
    policy_log_density sums only actual selected policy log probabilities,
    including a sampled STOP. Do not pass the physical joint log density.
    costs include all paid init/policy/refinement/emission fees in root units.
    histories retain the observed state, budget, control time and complete ledger.
    A declaration of behavior_theta/freshness is not proof of the callback's law.
    """

    emissions: torch.Tensor
    policy_log_density: torch.Tensor
    terminal_discount: torch.Tensor
    discounted_cost: torch.Tensor
    policy_calls: torch.Tensor
    behavior_theta: torch.Tensor
    histories: object
    identity: dict


def _f64(value, name, shape=None, *, fixed=False):
    if (not isinstance(value, torch.Tensor) or value.device.type != "cpu"
            or value.dtype != torch.float64 or value.layout != torch.strided):
        raise TypeError(name + " must be a strided CPU float64 tensor")
    if not bool(torch.isfinite(value).all()):
        raise ValueError(name + " must be finite")
    if shape is not None and tuple(value.shape) != tuple(shape):
        raise ValueError(name + " has the wrong shape")
    if fixed and value.requires_grad:
        raise ValueError(name + " must be explicitly detached")
    return value


def _fixed_rows(batch, behavior):
    if not isinstance(batch, PolicyBatch):
        raise TypeError("collect must return PolicyBatch")
    logs = _f64(batch.policy_log_density, "policy log density")
    if logs.ndim != 2 or min(logs.shape) < 1:
        raise ValueError("policy log density must have nonempty [P,M] shape")
    shape = tuple(logs.shape)
    if bool((logs > 0).any()):
        raise ValueError("a sum of log action probabilities cannot be positive")
    discount = _f64(batch.terminal_discount, "terminal discount", shape, fixed=True)
    cost = _f64(batch.discounted_cost, "discounted cost", shape, fixed=True)
    if bool(((discount <= 0) | (discount > 1) | (cost < 0)).any()):
        raise ValueError("require discount in (0,1] and nonnegative paid costs")
    calls = batch.policy_calls
    if (not isinstance(calls, torch.Tensor) or calls.device.type != "cpu"
            or calls.dtype != torch.int64 or calls.layout != torch.strided
            or tuple(calls.shape) != shape or bool((calls < 0).any())):
        raise ValueError("policy_calls must be nonnegative CPU int64 [P,M]")
    if bool(((calls == 0) & (logs.detach() != 0)).any()):
        raise ValueError("a forced terminal without a policy call has zero policy log density")
    if bool((calls > 0).any()) and not logs.requires_grad:
        raise ValueError("selected policy log probabilities have lost their graph")
    declared = _f64(batch.behavior_theta, "behavior_theta", (147,), fixed=True)
    if not torch.equal(declared, behavior):
        raise ValueError("behavior-policy declaration does not match this proposal")
    output = batch.emissions
    if (not isinstance(output, torch.Tensor) or output.layout != torch.strided
            or not output.is_floating_point() or output.ndim < 3
            or tuple(output.shape[:2]) != shape or output.requires_grad
            or not bool(torch.isfinite(output).all())):
        raise ValueError("emissions must be detached finite floating [P,M,...] outputs")
    required = ("environment_id", "cost_contract_id", "batch_id", "prompt_split_id")
    if (not isinstance(batch.identity, dict)
            or any(not isinstance(batch.identity.get(k), str)
                   or not batch.identity[k] for k in required)):
        raise ValueError("explicit environment/cost/batch/prompt identities are required")
    if (not isinstance(batch.histories, (tuple, list)) or len(batch.histories) != shape[0]
            or any(not isinstance(row, (tuple, list)) or len(row) != shape[1]
                   for row in batch.histories)):
        raise ValueError("histories must retain every prompt/replica")
    for row in batch.histories:
        for history in row:
            if (not isinstance(history, dict)
                    or not all(k in history for k in
                               ("events", "state", "budget", "control_time", "ledger",
                                "terminal_reason"))):
                raise ValueError("history must retain state, time, budget, events and ledger")
    return shape


def propose_policy_only_step(
        theta, collect, score, targets, *, scorer_id, prompt_weights,
        mode, eta, bounds, center, learning_rate, normalizer_z=None,
        normalizer_id=None):
    """Return one SGD-ascent candidate, full traces and an explicitly named objective.

    collect(full_theta) must generate fresh actual-law trajectories at that theta;
    it receives no targets. score(detached_emissions, targets) returns fixed
    external qualities in [0,1], shaped [P,M]. Both callbacks' provenance,
    causality, costs and randomness remain caller obligations, not proved by SHA.

    eta>0 average_conditional_ce requires positive, detached per-prompt estimates
    of Z_c=E[exp(-eta*(R-center))|prompt], fitted independently of this rollout.
    Independence removes same-batch covariance, not reciprocal-normalizer bias.
    Exact conditional-CE gradients require exact Z_c (or a separately proved
    unbiased inverse estimator). This API does not certify either condition.

    Do not repeat this update on stale trajectories. Freeze and evaluate the
    returned candidate on fresh data before acceptance; this function never
    mutates the incumbent or claims a true improvement/global optimum.
    """
    initial = _f64(theta, "theta", (147,)).detach().clone()
    if mode not in MODES:
        raise ValueError("unknown objective mode")
    if not callable(collect) or not callable(score) or targets is None:
        raise ValueError("actual collect, external score and targets are required")
    if not isinstance(scorer_id, str) or not scorer_id:
        raise ValueError("a fixed external scorer identity is required")
    if (type(learning_rate) not in (int, float) or not math.isfinite(learning_rate)
            or learning_rate <= 0):
        raise ValueError("learning_rate must be fixed, finite and positive")
    if type(eta) not in (int, float) or not math.isfinite(eta) or eta < 0:
        raise ValueError("eta must be a fixed finite nonnegative scalar")
    if type(center) not in (int, float) or not math.isfinite(center):
        raise ValueError("center must be one fixed finite global scalar")
    if (not isinstance(bounds, (tuple, list)) or len(bounds) != 2
            or any(type(x) not in (int, float) or not math.isfinite(x) for x in bounds)
            or bounds[0] >= bounds[1]):
        raise ValueError("bounds must be a fixed finite ordered pair")
    bounds = tuple(bounds)
    weights = _f64(prompt_weights, "prompt weights", fixed=True).clone()
    if (weights.ndim != 1 or weights.numel() < 1 or bool((weights < 0).any())
            or abs(float(weights.sum()) - 1.0) > 1e-12):
        raise ValueError("predeclared prompt weights must be nonnegative and sum to one")
    z = None
    approximation = "none_for_the_declared_expected_utility_gradient"
    if mode == "average_conditional_ce" and eta > 0:
        z = _f64(normalizer_z, "independent normalizer", weights.shape, fixed=True).clone()
        if bool((z <= 0).any()) or not isinstance(normalizer_id, str) or not normalizer_id:
            raise ValueError("positive normalizers and their frozen identity are required")
        approximation = "conditional_CE_gradient_uses_a_supplied_inverse_normalizer"
    elif normalizer_z is not None or normalizer_id is not None:
        raise ValueError("this objective does not use a normalizer")
    phi = initial[42:127].clone().requires_grad_(True)
    full = torch.cat((initial[:42].clone(), phi, initial[127:].clone()))
    batch = collect(full)
    if not torch.equal(full.detach(), initial):
        raise RuntimeError("collection mutated the supplied parameter tensor")
    shape = _fixed_rows(batch, initial)
    if mode == "fixed_prompt" and shape[0] != 1:
        raise ValueError("fixed_prompt requires exactly one prompt")
    if weights.shape != (shape[0],):
        raise ValueError("prompt weights do not match the collected prompt groups")
    with torch.no_grad():
        quality = score(batch.emissions, targets)
    quality = _f64(quality, "external quality", shape, fixed=True).clone()
    if bool(((quality < 0) | (quality > 1)).any()):
        raise ValueError("external quality escaped its predeclared [0,1] range")
    reward = batch.terminal_discount * quality - batch.discounted_cost
    # A zero-call batch retains a genuine zero gradient on all 85 coordinates.
    policy_logs = batch.policy_log_density + 0.0 * phi[0]
    estimates = entropic_partition_utility(
        reward, policy_logs, eta, bounds=bounds, center=center, sample_dim=1)
    coefficients = weights if z is None else weights / z
    _f64(coefficients, "fixed gradient coefficients", weights.shape, fixed=True)
    loss = -(coefficients * estimates).sum()
    _f64(loss, "actor surrogate")
    (gradient,) = torch.autograd.grad(loss, phi, create_graph=False)
    _f64(gradient, "policy loss gradient", (85,))
    proposal = initial.clone()
    proposal[42:127] = initial[42:127] - float(learning_rate) * gradient.detach()
    _f64(proposal, "candidate", (147,), fixed=True)
    if (not torch.equal(theta.detach(), initial) or not torch.equal(full.detach(), initial)
            or not torch.equal(proposal[:42], initial[:42])
            or not torch.equal(proposal[127:], initial[127:])):
        raise RuntimeError("incumbent or frozen-parameter identity changed")
    return {
        "candidate_theta": proposal, "incumbent_theta": initial,
        "policy_loss_gradient": gradient.detach(), "loss": loss.detach(),
        "sample_partition_utility": estimates.detach(), "external_quality": quality,
        "net_return": reward.detach(), "prompt_weights": weights,
        "normalizer_z": z,
        "normalizer_id": normalizer_id, "mode": mode, "gradient_approximation": approximation,
        "risk": {"eta": eta, "bounds": tuple(bounds), "center": center},
        "scorer_id": scorer_id, "batch_identity": dict(batch.identity),
        "histories": batch.histories, "accepted": False,
        "acceptance": "requires_fresh_independent_evaluation",
    }
