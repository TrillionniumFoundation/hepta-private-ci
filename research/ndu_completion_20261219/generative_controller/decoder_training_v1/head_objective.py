"""Fixed-base low-rank output head and exponential paired-score surrogate.

The transformer is external and frozen. This module neither samples inputs nor
opens labels, runs a model body, selects checkpoints, or changes the base weight.
"""
import hashlib
import json
import math

import torch
from torch import nn
from torch.nn import functional as functional


def require(condition, message):
    if not condition:
        raise ValueError(message)


class FrozenBaseHead(nn.Module):
    """Compute FP32 legal logits using a frozen base plus unmerged BA increment."""

    def __init__(self, base_weight, rank, alpha, seed):
        super().__init__()
        require(base_weight.ndim == 2 and base_weight.is_floating_point(), "two-dimensional floating base weight")
        require(not base_weight.requires_grad, "base weight must be frozen before adapter creation")
        require(type(rank) is int and 0 < rank <= min(base_weight.shape), "positive bounded adapter rank")
        require(type(alpha) in (int, float) and math.isfinite(alpha) and alpha > 0, "positive finite alpha")
        require(type(seed) is int and 0 <= seed < 2**63, "nonnegative initialization seed")
        self.register_buffer("base_weight", base_weight.detach(), persistent=False)
        self.rank, self.alpha = rank, float(alpha)
        generator = torch.Generator(device="cpu")
        generator.manual_seed(seed)
        a = torch.randn((rank, base_weight.shape[1]), generator=generator, dtype=torch.float32)
        a = a / math.sqrt(base_weight.shape[1])
        self.a = nn.Parameter(a.to(base_weight.device))
        self.b = nn.Parameter(torch.zeros((base_weight.shape[0], rank), dtype=torch.float32, device=base_weight.device))

    def legal_logits(self, hidden, legal_ids):
        require(hidden.ndim == 1 and hidden.is_floating_point() and hidden.shape[0] == self.base_weight.shape[1], "one complete floating hidden vector")
        require(hidden.device == self.base_weight.device and not hidden.requires_grad, "detached same-device frozen hidden vector")
        require(self.a.dtype == self.b.dtype == torch.float32 and self.a.device == self.b.device == hidden.device,
                "FP32 same-device adapter parameters")
        require(isinstance(legal_ids, (tuple, list)) and len(legal_ids) > 0, "nonempty explicit legal support")
        require(all(type(value) is int and 0 <= value < self.base_weight.shape[0] for value in legal_ids)
                and list(legal_ids) == sorted(set(legal_ids)), "sorted unique in-range legal token IDs")
        require(torch.isfinite(hidden).all().item(), "finite frozen hidden values")
        ids = torch.tensor(legal_ids, dtype=torch.long, device=hidden.device)
        with torch.autocast(device_type=hidden.device.type, enabled=False):
            vector = hidden.to(dtype=torch.float32)
            base = functional.linear(vector, self.base_weight.index_select(0, ids).to(dtype=torch.float32))
            increment = functional.linear(functional.linear(vector, self.a), self.b.index_select(0, ids))
            logits = base + (self.alpha / self.rank) * increment
        require(torch.isfinite(logits).all().item(), "finite legal logits")
        return logits

    def log_distribution(self, hidden, legal_ids, temperature):
        require(type(temperature) in (int, float) and math.isfinite(temperature) and temperature > 0,
                "positive finite fixed temperature")
        with torch.autocast(device_type=hidden.device.type, enabled=False):
            logits = self.legal_logits(hidden, legal_ids) / float(temperature)
            values = torch.log_softmax(logits, dim=0)
            probabilities = values.exp()
        require(values.dtype == probabilities.dtype == torch.float32, "FP32 normalized law")
        require(torch.isfinite(values).all().item() and torch.isfinite(probabilities).all().item(), "finite normalized law")
        require((probabilities > 0).all().item(), "full legal support has floating-point underflow")
        return values

    def parameter_identity(self):
        # Caller accounts this CPU copy/hash time; only adapter state is covered.
        digest = hashlib.sha256()
        specification = {"rank": self.rank, "alpha": self.alpha,
                         "arithmetic": "FP32 base selected-row product plus FP32 unmerged low-rank increment",
                         "base_shape": list(self.base_weight.shape)}
        digest.update(json.dumps(specification, sort_keys=True, separators=(",", ":")).encode())
        for name, tensor in (("a", self.a), ("b", self.b)):
            digest.update(name.encode())
            digest.update(tensor.detach().to(device="cpu").contiguous().numpy().tobytes())
        return digest.hexdigest()


def replay_log_probability(head, observations, temperature, parameter_identity):
    """Replay the exact stored hidden path before any update; do not rerun body."""
    require(head.parameter_identity() == parameter_identity, "sampling and replay adapter versions differ")
    require(isinstance(observations, list) and 0 < len(observations) <= 64, "bounded nonempty path observations")
    terms = []
    for step in observations:
        legal = step["legal_token_ids"]
        token = step["selected_token_id"]
        require(type(token) is int and token in legal, "selected token belongs to recorded legal support")
        values = head.log_distribution(step["hidden"], legal, temperature)
        chosen = values[legal.index(token)]
        observed = step["selected_log_probability"]
        require(type(observed) in (int, float) and math.isfinite(observed), "finite stored selected log probability")
        require(chosen.detach().item() == observed, "same-head sampling/replay log probability differs")
        terms.append(chosen)
    require(head.parameter_identity() == parameter_identity, "adapter changed during probability replay")
    return torch.stack(terms).sum()


def exponential_weight(quality, output_tokens, eta):
    require(type(quality) in (int, float) and math.isfinite(quality) and 0 <= quality <= 1,
            "fixed terminal quality within unit interval")
    require(type(output_tokens) is int and 1 <= output_tokens <= 64, "actual bounded output count including EOS")
    require(type(eta) in (int, float) and math.isfinite(eta) and eta >= 0, "finite nonnegative token price")
    weight = math.exp(float(eta) * output_tokens - float(quality))
    require(math.isfinite(weight) and weight > 0, "finite positive exponential terminal weight")
    return weight


def paired_surrogate(first_weight, second_weight, first_log_probability, second_log_probability):
    """Its gradient estimates dE[w]; independent sampling is a caller obligation."""
    require(all(type(value) in (int, float) and math.isfinite(value) and value > 0
                for value in (first_weight, second_weight)), "two positive fixed terminal weights")
    require(first_log_probability.ndim == second_log_probability.ndim == 0, "scalar complete-path log probabilities")
    require(first_log_probability.device == second_log_probability.device, "paired paths on one device")
    require(torch.isfinite(first_log_probability).item() and torch.isfinite(second_log_probability).item(),
            "finite complete-path log probabilities")
    coefficient = first_log_probability.new_tensor(0.5 * (first_weight - second_weight)).detach()
    return coefficient * (first_log_probability - second_log_probability)
