"""Autodifferentiable bridge to the existing JointLowCost model, not a new model."""

import torch


def terminal_law(model, inputs, target, label, greedy=False):
    tree = model.tree(inputs)
    mass = model.terminal_mass(tree, model.action_probabilities(tree, greedy=greedy))
    quality = model.flat_rewards(tree, target, label)
    return mass, quality - 5e-6 * model.costs, quality


def log_mass(mass):
    positive = mass > 0
    safe = torch.where(positive, mass, torch.ones_like(mass))
    return torch.where(positive, safe.log(), torch.full_like(mass, -torch.inf))


def conditional_utility(mass, reward, risk_aversion):
    if risk_aversion == 0:
        return (mass * reward).sum(-1)
    if risk_aversion < 0:
        raise ValueError("Risk aversion must be nonnegative")
    return -torch.logsumexp(log_mass(mass) - risk_aversion * reward, dim=-1) / risk_aversion


class ConditionalCritic(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.network = torch.nn.Sequential(torch.nn.Linear(128, 32), torch.nn.Tanh(), torch.nn.Linear(32, 1))
        torch.nn.init.zeros_(self.network[-1].weight)
        torch.nn.init.constant_(self.network[-1].bias, -1.0)

    def forward(self, inputs):
        return -0.07248 + 1.07248 * self.network(inputs).squeeze(-1).sigmoid()


def selected_oce_losses(mass, reward, critic, risk_aversion, samples, generator):
    if risk_aversion <= 0 or samples < 1:
        raise ValueError("Positive risk and at least one independent draw are required")
    selected = torch.multinomial(mass.detach(), samples, replacement=True, generator=generator)
    selected_reward = reward.gather(-1, selected)
    selected_log_mass = log_mass(mass).gather(-1, selected)
    exponent = -risk_aversion * (selected_reward.detach() - critic.detach()[:, None])
    path_weight = exponent.exp()
    score_weight = -exponent.expm1() / risk_aversion
    baseline = ((score_weight.sum(-1, keepdim=True) - score_weight) / (samples - 1)
                if samples > 1 else torch.zeros_like(score_weight))
    surrogate = path_weight * selected_reward + (score_weight - baseline) * selected_log_mass
    critic_value = critic[:, None] - (-risk_aversion * (selected_reward.detach() - critic[:, None])).expm1() / risk_aversion
    return -surrogate.mean(), -critic_value.mean()
