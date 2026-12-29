"""Declared two-step Riccati objectives over one retained InitialState trace."""
from dataclasses import dataclass
import math

import torch


@dataclass(frozen=True)
class NduProfile:
    mode: str
    step_cost: float = 1.0 / 64.0
    kappa: float = 1.0 / 16.0
    temperature: float = 1.0 / 8.0
    terminal_lower: float = -4.0
    terminal_upper: float = 0.0

    def validate(self):
        if type(self.mode) is not str or self.mode not in ("policy", "normalized_bellman"):
            raise ValueError("unknown_objective")
        values = (self.step_cost, self.kappa, self.temperature,
                  self.terminal_lower, self.terminal_upper)
        if not all(type(value) in (int, float) and math.isfinite(value) for value in values):
            raise ValueError("nonfinite_profile")
        if not 0.0 <= self.step_cost <= 1.0:
            raise ValueError("step_cost_domain")
        if not 0.0 <= self.kappa <= 0.25:
            raise ValueError("declared_clock_domain")
        if not 0.03125 <= self.temperature <= 0.5:
            raise ValueError("temperature_domain")
        if (self.terminal_lower, self.terminal_upper) != (-4.0, 0.0):
            raise ValueError("canonical_terminal_range_required")


def flow(value, growth):
    return 4.0 * growth * value / (4.0 + (1.0 - growth) * value)


def finite_range(value, label):
    if (not bool(torch.isfinite(value).all())
            or bool((value < -4.0).any()) or bool((value > 0.0).any())):
        raise ValueError(label)


def _conditional_logs(actor_logits, path_logs):
    if len(actor_logits) != 5:
        raise ValueError("five_actual_actor_outputs_required")
    logs = tuple(logits.log_softmax(-1) for logits in actor_logits)
    rebuilt = [logs[0][:, 0]]
    for first in range(4):
        rebuilt.append(logs[0][:, first + 1] + logs[first + 1][:, 0])
    for first in range(4):
        for second in range(4):
            rebuilt.append(logs[0][:, first + 1] + logs[first + 1][:, second + 1])
    if not torch.equal(torch.stack(rebuilt, dim=1), path_logs):
        raise ValueError("original_path_log_binding")
    return logs


def evaluate(costs, path_logs, actor_logits, profile, node_prefix, retained):
    """Internal consumer; the attempt passes its own live retained tensors."""
    profile.validate()
    if costs.ndim != 2 or costs.shape[1] != 21 or path_logs.shape != costs.shape:
        raise ValueError("twenty_one_stopped_paths_required")
    if costs.shape[0] < 1 or costs.shape[0] > 4:
        raise ValueError("context_cap")
    terminal = -costs
    retained["terminal"] = terminal
    finite_range(terminal, "terminal_out_of_declared_domain")
    logs = _conditional_logs(actor_logits, path_logs)
    growth = math.exp(profile.kappa)
    values = retained["values"]
    action_values = retained["action_values"]
    weights = retained["weights"]
    for index in range(5, 21):
        values[index] = terminal[:, index]
        node_prefix.append({"node": index, "phase": "terminal"})
    for index in (4, 3, 2, 1, 0):
        children = ([1, 2, 3, 4] if index == 0 else
                    list(range(5 + 4 * (index - 1), 9 + 4 * (index - 1))))
        rows = [terminal[:, index]]
        rows.extend(flow(values[child], growth) for child in children)
        q = torch.stack(rows, dim=-1)
        action_values[index] = q
        finite_range(q, "action_out_of_declared_domain")
        if profile.mode == "policy":
            weight = logs[index].exp()
            value = (weight * q).sum(-1)
        else:
            weight = (q / profile.temperature).softmax(-1)
            value = profile.temperature * (
                torch.logsumexp(q / profile.temperature, dim=-1) - math.log(5.0))
        weights[index], values[index] = weight, value
        finite_range(value, "node_out_of_declared_domain")
        node_prefix.append({"node": index, "phase": "decision"})
    root = values[0].mean()
    retained["root"] = root
    if not root.requires_grad:
        raise ValueError("detached_root")
    return root, terminal, values, action_values, weights


def gradient_presence(mode, names, observed_modes):
    """An unused actor head in the S objective is intentional, never invented."""
    observed = set(observed_modes)
    result = {}
    for name in names:
        used = not name.startswith("encoders.") or int(name.split(".")[1]) in observed
        if mode == "normalized_bellman" and name in ("actor.weight", "actor.bias"):
            used = False
        result[name] = used
    return result
