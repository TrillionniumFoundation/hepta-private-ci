"""Small, fully specified encoders for a fixed acoustic-feature experiment.

The financial and linearized encoders share the actual finite-Newton kernel.
The LIF and SDPA models are explicit reference configurations, not searches for
the strongest published SNN or attention system.
"""

import math

import torch
from torch import nn
from torch.nn import functional as functional

from vectorized_torch_smooth import TorchSmoothFlow


class SmoothEncoder(nn.Module):
    def __init__(self, table_path, mode, substeps=16):
        super().__init__()
        self.cells = 8
        self.substeps = substeps
        self.flow = TorchSmoothFlow(table_path, mode=mode, track_guard=True)
        self.input = nn.Linear(16, self.cells)
        self.raw_connection = nn.Parameter(torch.empty(self.cells, self.cells))
        self.readout = nn.Linear(8*self.cells, 10)
        nn.init.normal_(self.input.weight, std=1/math.sqrt(16))
        nn.init.zeros_(self.input.bias)
        nn.init.normal_(self.raw_connection, std=.2)
        nn.init.normal_(self.readout.weight, std=1/math.sqrt(8*self.cells))
        nn.init.zeros_(self.readout.bias)

    def forward(self, features):
        state = self.flow.initial_state(len(features), self.cells,
                                        device=features.device, dtype=features.dtype)
        origin = self.flow.as_physical(state)
        connection = .5*torch.tanh(self.raw_connection)/self.cells
        scales = features.new_tensor([.05, .02, .1, .1])
        physical, counts = [], torch.zeros((len(features), self.cells),
                                            device=features.device, dtype=torch.int64)
        for frame in range(features.shape[1]):
            drive = .05*torch.tanh(self.input(features[:, frame]))
            for _ in range(self.substeps):
                previous_x = state[..., 0].detach()
                state = self.flow.step(state, connection, drive, dt=1/128)
                counts = counts+((previous_x > 0) & (state[..., 0].detach() <= 0))
            physical.append(((self.flow.as_physical(state)-origin)/scales).flatten(1))
        history = torch.stack(physical, dim=1)
        representation = torch.cat((history.mean(dim=1), history[:, -1]), dim=1)
        logits = self.readout(representation)
        diagnostics = {"downcrossings": counts.sum(dim=1).detach(),
                       "event_samples": (counts.sum(dim=1) > 0).detach(),
                       "per_cell_events": counts.detach()}
        return logits, diagnostics

    def validate_execution(self):
        return self.flow.diagnostics(require_valid=True)


class SurrogateStep(torch.autograd.Function):
    @staticmethod
    def forward(ctx, value):
        ctx.save_for_backward(value)
        return (value >= 0).to(value.dtype)

    @staticmethod
    def backward(ctx, gradient):
        value, = ctx.saved_tensors
        return gradient/(1+value.abs()).square()


class LifEncoder(nn.Module):
    def __init__(self, substeps=16):
        super().__init__()
        self.cells, self.substeps = 16, substeps
        self.input = nn.Linear(16, self.cells)
        self.raw_connection = nn.Parameter(torch.empty(self.cells, self.cells))
        self.readout = nn.Linear(2*self.cells, 10)
        nn.init.normal_(self.input.weight, std=1/math.sqrt(16))
        nn.init.zeros_(self.input.bias)
        nn.init.normal_(self.raw_connection, std=.2)
        nn.init.normal_(self.readout.weight, std=1/math.sqrt(2*self.cells))
        nn.init.zeros_(self.readout.bias)

    def forward(self, features):
        voltage = features.new_zeros((len(features), self.cells))
        previous_spike, accumulated = torch.zeros_like(voltage), torch.zeros_like(voltage)
        connection = .5*torch.tanh(self.raw_connection)/self.cells
        leak = math.exp(-(1/128)/.1)
        for frame in range(features.shape[1]):
            current = functional.softplus(self.input(features[:, frame]))
            for _ in range(self.substeps):
                candidate = leak*voltage+(1-leak)*(current+previous_spike@connection.T)
                spike = SurrogateStep.apply(candidate-1.)
                # The reset has a detached spike, as explicitly fixed by this baseline.
                voltage = candidate-spike.detach()
                previous_spike = spike
                accumulated = accumulated+spike
        rate = accumulated/(features.shape[1]*self.substeps)
        logits = self.readout(torch.cat((rate, voltage), dim=1))
        return logits, {"spikes": accumulated.detach().sum(dim=1),
                        "event_samples": (accumulated.detach().sum(dim=1) > 0),
                        "per_cell_events": accumulated.detach().to(torch.int64)}

    def validate_execution(self):
        return {"finite_checked_by_experiment": True,
                "gradient": "fast-sigmoid surrogate, detached subtractive reset"}


class AttentionEncoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.input = nn.Linear(16, 8)
        self.position = nn.Parameter(torch.empty(6, 8))
        self.norm_attention = nn.LayerNorm(8)
        self.qkv = nn.Linear(8, 24)
        self.output = nn.Linear(8, 8)
        self.norm_feedforward = nn.LayerNorm(8)
        self.feedforward = nn.Sequential(nn.Linear(8, 16), nn.GELU(), nn.Linear(16, 8))
        self.readout = nn.Linear(16, 10)
        nn.init.normal_(self.position, std=.02)

    def forward(self, features):
        hidden = self.input(features)+self.position
        query, key, value = self.qkv(self.norm_attention(hidden)).chunk(3, dim=-1)
        heads = [item.reshape(len(features), 6, 2, 4).transpose(1, 2)
                 for item in (query, key, value)]
        attended = functional.scaled_dot_product_attention(*heads, dropout_p=0., is_causal=False)
        attended = attended.transpose(1, 2).reshape(len(features), 6, 8)
        hidden = hidden+self.output(attended)
        hidden = hidden+self.feedforward(self.norm_feedforward(hidden))
        logits = self.readout(torch.cat((hidden.mean(dim=1), hidden[:, -1]), dim=1))
        return logits, {}

    def validate_execution(self):
        return {"finite_checked_by_experiment": True, "attention": "two heads, noncausal, no dropout"}


def make_model(name, table_path, substeps):
    if name == "hcsn":
        return SmoothEncoder(table_path, "financial", substeps)
    if name == "linearized_hcsn":
        return SmoothEncoder(table_path, "linearized", substeps)
    if name == "lif":
        return LifEncoder(substeps)
    if name == "sdpa":
        return AttentionEncoder()
    raise ValueError("unknown predeclared model: "+name)
