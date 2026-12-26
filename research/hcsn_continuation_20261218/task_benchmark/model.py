"""Label-only classifiers with a restricted zero-drift renewal encoder.

These analytic populations are functions of a whole sensor window. They are
not the moving-boundary, coupled density-state network.
"""

import math

import torch
from torch import nn
from torch.nn.attention import SDPBackend, sdpa_kernel

HORIZON = 0.5
RESET_MARGIN = 0.17
LOWER = (0.05, 0.15, 0.1, 0.1)
UPPER = (1.0, 0.8, 0.35, 2.0)
FLAT_MODELS = ("hcsn", "gelu", "lif")
PARAMETER_COUNTS = {"hcsn": 102174, "gelu": 102174, "lif": 102174,
                    "transformer": 107142}


def primitives(parameters):
    """Return [call, C1 risk, expected count, terminal rate] in the stated box.

    Last axis: [initial margin, diffusion, refractory, kappa]. The six terms
    cover refractory >= 0.1 and horizon = 0.5. Inactive durations use a finite
    placeholder before exact zero masking; positive durations are not clamped.
    """
    if parameters.shape[-1] != 4:
        raise ValueError("last axis must contain x, sigma, refractory, kappa")
    x, sigma, refractory, kappa = parameters.unbind(-1)
    z = x / (sigma * math.sqrt(HORIZON))
    tail = torch.special.erfc(z / math.sqrt(2))
    normal = torch.exp(-0.5 * z.square()) / math.sqrt(2 * math.pi)
    call = kappa * x.square()
    risk = (1 - z.square()) * tail + 2 * z * normal
    k = torch.arange(6, dtype=parameters.dtype, device=parameters.device)
    duration = HORIZON - refractory[..., None] * k
    active = duration > 0
    safe_duration = torch.where(active, duration, torch.ones_like(duration))
    distance = x[..., None] + RESET_MARGIN * k
    scaled = distance / (sigma[..., None] * safe_duration.sqrt())
    count_terms = torch.special.erfc(scaled / math.sqrt(2))
    rate_terms = (distance * torch.exp(-0.5 * scaled.square())
                  / (sigma[..., None] * math.sqrt(2 * math.pi)
                     * safe_duration.pow(1.5)))
    count = torch.where(active, count_terms, 0).sum(-1)
    rate = torch.where(active, rate_terms, 0).sum(-1)
    return torch.stack((call, risk, count, rate), -1)


class TriangularSpike(torch.autograd.Function):
    """Hard forward threshold and declared width-one triangular surrogate."""

    @staticmethod
    def forward(ctx, voltage_minus_threshold):
        ctx.save_for_backward(voltage_minus_threshold)
        return (voltage_minus_threshold >= 0).to(voltage_minus_threshold.dtype)

    @staticmethod
    def backward(ctx, output_gradient):
        (offset,) = ctx.saved_tensors
        return output_gradient * torch.clamp(1 - offset.abs(), min=0)


class FlatClassifier(nn.Module):
    def __init__(self, kind):
        super().__init__()
        if kind not in FLAT_MODELS:
            raise ValueError("unknown flat classifier")
        self.kind = kind
        self.projection = nn.Linear(128 * 9, 88)
        self.normalization = nn.LayerNorm(88, eps=1e-5)
        self.readout = nn.Linear(88, 6)

    def features(self, signals):
        current = self.projection(signals.flatten(1))
        if self.kind == "hcsn":
            logits = current.reshape(-1, 22, 4)
            low, high = logits.new_tensor(LOWER), logits.new_tensor(UPPER)
            parameters = low + (high - low) * torch.sigmoid(logits)
            raw = primitives(parameters)
            features = (raw * raw.new_tensor((1, 1, 1, HORIZON))).flatten(1)
        elif self.kind == "gelu":
            features = torch.nn.functional.gelu(current, approximate="none")
        else:
            voltage, spikes = torch.zeros_like(current), torch.zeros_like(current)
            for _ in range(8):
                voltage = 0.9 * voltage + current
                spike = TriangularSpike.apply(voltage - 1.0)
                voltage = voltage - spike.detach()
                spikes = spikes + spike
            features = spikes / 8
        return self.normalization(features)

    def forward(self, signals):
        return self.readout(self.features(signals))


class SequenceTransformer(nn.Module):
    def __init__(self):
        super().__init__()
        self.projection = nn.Linear(9, 96)
        self.position = nn.Parameter(torch.empty(1, 128, 96))
        nn.init.normal_(self.position, std=0.02)
        self.encoder = nn.TransformerEncoderLayer(
            96, 3, dim_feedforward=288, dropout=0.0, activation="gelu",
            batch_first=True, norm_first=False, layer_norm_eps=1e-5)
        self.readout = nn.Linear(96, 6)

    def forward(self, signals):
        with sdpa_kernel(SDPBackend.MATH):
            encoded = self.encoder(self.projection(signals) + self.position)
        return self.readout(encoded.mean(1))


def make_model(kind, seed):
    """Flat models and frozen HCSN share identical initialization per seed."""
    if kind not in PARAMETER_COUNTS:
        raise ValueError("unknown classifier")
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(seed)
        model = FlatClassifier(kind) if kind in FLAT_MODELS else SequenceTransformer()
    count = sum(parameter.numel() for parameter in model.parameters())
    if count != PARAMETER_COUNTS[kind]:
        raise ValueError("model parameter count changed")
    return model
