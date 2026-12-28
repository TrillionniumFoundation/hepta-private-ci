"""Actual boundary-only downstream encoders for the real speech experiment.

The earlier frozen eight-cell/all-state model remains a synthetic qualification
object. This separate sixteen-cell model gives the classifier only the same
normalized boundary value emitted on inter-cell wires.
"""

import math

import torch
from torch import nn

from speech_models import AttentionEncoder, LifEncoder
from vectorized_torch_smooth import TorchSmoothFlow, _boundary_value


class BoundaryEncoder(nn.Module):
    def __init__(self, table_path, mode, substeps=16):
        super().__init__()
        self.cells, self.substeps = 16, substeps
        self.flow = TorchSmoothFlow(table_path, mode=mode, track_guard=True)
        self.input = nn.Linear(16, self.cells)
        self.raw_connection = nn.Parameter(torch.empty(self.cells, self.cells))
        self.readout = nn.Linear(2*self.cells, 10)
        nn.init.normal_(self.input.weight, std=1/math.sqrt(16))
        nn.init.zeros_(self.input.bias)
        nn.init.normal_(self.raw_connection, std=.2)
        nn.init.normal_(self.readout.weight, std=1/math.sqrt(2*self.cells))
        nn.init.zeros_(self.readout.bias)

    def emitted_boundary(self, state):
        constants = self.flow._constants(state)
        return _boundary_value(torch.tanh(state[..., 2]), constants["beta"], self.flow.half)

    def forward(self, features):
        state = self.flow.initial_state(len(features), self.cells,
                                        device=features.device, dtype=features.dtype)
        initial_message = self.emitted_boundary(state)
        connection = .5*torch.tanh(self.raw_connection)/self.cells
        messages = []
        counts = torch.zeros((len(features), self.cells), device=features.device, dtype=torch.int64)
        for frame in range(features.shape[1]):
            drive = .05*torch.tanh(self.input(features[:, frame]))
            for _ in range(self.substeps):
                previous_x = state[..., 0].detach()
                state = self.flow.step(state, connection, drive, dt=1/128)
                counts = counts+((previous_x > 0) & (state[..., 0].detach() <= 0))
            messages.append((self.emitted_boundary(state)-initial_message)/.05)
        history = torch.stack(messages, dim=1)
        representation = torch.cat((history.mean(dim=1), history[:, -1]), dim=1)
        logits = self.readout(representation)
        return logits, {"downcrossings": counts.sum(dim=1).detach(),
                        "event_samples": (counts.sum(dim=1) > 0).detach(),
                        "per_cell_events": counts.detach()}

    def validate_execution(self):
        return self.flow.diagnostics(require_valid=True)


def make_model(name, table_path, substeps):
    if name == "hcsn":
        return BoundaryEncoder(table_path, "financial", substeps)
    if name == "linearized_hcsn":
        return BoundaryEncoder(table_path, "linearized", substeps)
    if name == "lif":
        return LifEncoder(substeps)
    if name == "sdpa":
        return AttentionEncoder()
    raise ValueError("unknown boundary-study model: "+name)
