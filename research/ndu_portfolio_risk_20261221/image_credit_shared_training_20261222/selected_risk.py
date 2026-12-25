"""OCE on genuinely selected paths; the critic has no shared model parameters."""

import math

import torch

from path_math import Work, score
from selected_paths import draft, rollout


def leaf_indices(path):
    initial = path["draws"][0]["index"]
    route = path["route"]
    offsets = torch.tensor((0, 10, 110, 210, 220), dtype=torch.int64)
    refined = (route == 1) | (route == 2) | (route == 4)
    return offsets[route] + torch.where(refined, initial * 10 + path["token"], initial)


def selected_batch(model, inputs, target, label, samples, generator, choice_times=None):
    if type(samples) is not int or samples < 1:
        raise ValueError("Positive integer sample count required")
    work = Work(model)
    shared = draft(model, inputs, work)
    rewards, log_probabilities, leaves, routes, costs = [], [], [], [], []
    for _ in range(samples):
        path = rollout(model, shared, work, generator=generator, choice_times=choice_times)
        rewards.append(score(path, target, label)["value"])
        log_probabilities.append(path["pi_logp"])
        leaves.append(leaf_indices(path))
        routes.append(path["route"])
        costs.append(path["inference_macs"])
    return dict(reward=torch.stack(rewards, -1), log_probability=torch.stack(log_probabilities, -1),
                leaf=torch.stack(leaves, -1), route=torch.stack(routes, -1),
                inference_macs=torch.stack(costs, -1), forward_macs=work.macs,
                calls=work.calls, full_tree_calls=0)


def oce_from_paths(reward, log_probability, critic, risk_aversion=5.0):
    if not math.isfinite(risk_aversion) or risk_aversion <= 0:
        raise ValueError("Finite positive risk aversion required")
    if reward.ndim != 2 or reward.shape != log_probability.shape or 0 in reward.shape:
        raise ValueError("Expected nonempty matching [input, draw] tensors")
    if critic.shape != reward.shape[:1]:
        raise ValueError("Critic must have one value per input")
    values = (reward, log_probability, critic)
    if any(value.dtype != torch.float64 or value.device.type != "cpu"
           or not bool(torch.isfinite(value).all()) for value in values):
        raise ValueError("This qualification requires finite float64 CPU tensors")
    exponent = -risk_aversion * (reward.detach() - critic.detach()[:, None])
    weight = exponent.exp()
    coefficient = -exponent.expm1() / risk_aversion
    samples = reward.shape[-1]
    baseline = ((coefficient.sum(-1, keepdim=True) - coefficient) / (samples - 1)
                if samples > 1 else torch.zeros_like(coefficient))
    model_loss = -(weight * reward + (coefficient - baseline) * log_probability).mean()
    critic_objective = critic[:, None] - (
        -risk_aversion * (reward.detach() - critic[:, None])).expm1() / risk_aversion
    critic_loss = -critic_objective.mean()
    if not bool(torch.isfinite(model_loss)) or not bool(torch.isfinite(critic_loss)):
        raise FloatingPointError("Nonfinite selected OCE objective")
    return model_loss, critic_loss


def complete_zero_gradients(parameters):
    missing = 0
    for parameter in parameters:
        if not parameter.requires_grad:
            parameter.grad = None
            continue
        if parameter.grad is None:
            parameter.grad = torch.zeros_like(parameter)
            missing += 1
        if not bool(torch.isfinite(parameter.grad).all()):
            raise FloatingPointError("Nonfinite gradient before optimizer update")
    return missing
