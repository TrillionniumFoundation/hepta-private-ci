"""Known physical replay configuration; unknown controller parameters excluded."""

import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

PARENT = Path(__file__).resolve().parents[1]
if str(PARENT) not in sys.path:
    sys.path.insert(0, str(PARENT))

from streaming_renewal.state import StreamProfile, StreamModel, begin
from streaming_renewal.transition import advance
from causal_network.model import Network, initial, rollout


NAMES = ("boundary_weights", "flux_weights", "input_weights", "bias")


@dataclass
class Counts:
    replay_calls_attempted: int = 0
    replay_cell_steps_requested: int = 0
    replay_cell_steps_completed: int = 0
    network_calls_attempted: int = 0
    network_cell_steps_requested: int = 0
    network_cell_steps_completed: int = 0
    backward_calls_attempted: int = 0
    backward_cell_steps_completed: int = 0
    loss_evaluations_completed: int = 0
    failures: list = field(default_factory=list)


class Known:
    def __init__(self, config):
        self.profile = StreamProfile(**config["profile"])
        self.models = tuple(StreamModel(self.profile, *row) for row in config["physical"])
        self.cells = len(self.models)
        self.inputs = int(config["input_channels"])
        for name in ("velocity", "anchors", "scales", "initial_boundary"):
            value = np.asarray(config[name], dtype=float)
            if value.shape != (self.cells,) or not np.isfinite(value).all():
                raise ValueError("invalid known " + name)
            value = value.copy()
            value.setflags(write=False)
            setattr(self, name, value)
        if np.any(self.velocity <= 0) or np.any(self.scales <= 0):
            raise ValueError("known velocities and scales must be positive")

    @property
    def parameter_count(self):
        return self.cells * (2 * self.cells + self.inputs + 1)


def pack(controller):
    return np.concatenate([np.asarray(controller[key], dtype=float).ravel() for key in NAMES])


def unpack(known, vector):
    vector = np.asarray(vector, dtype=float)
    if vector.shape != (known.parameter_count,) or not np.isfinite(vector).all():
        raise ValueError("finite controller vector required")
    out, start = {}, 0
    c, k = known.cells, known.inputs
    for key, shape in zip(NAMES, ((c, c), (c, c), (c, k), (c,))):
        size = int(np.prod(shape))
        out[key] = vector[start:start + size].reshape(shape)
        start += size
    return out


def make_network(known, vector):
    return Network(known.models, **unpack(known, vector), velocity=known.velocity,
                   anchors=known.anchors, scales=known.scales)


def observation(known, boundary, inputs):
    b, u = np.asarray(boundary, dtype=float), np.asarray(inputs, dtype=float)
    if (u.ndim != 2 or u.shape[1] != known.inputs or not len(u)
            or b.shape != (len(u) + 1, known.cells)
            or not np.isfinite(b).all() or not np.isfinite(u).all()
            or not np.array_equal(b[0], known.initial_boundary)):
        raise ValueError("finite boundary/input record with exact known initial boundary required")
    return {"boundary": b, "inputs": u}


def replay(known, observed, counts):
    """Read only the known physics and observed boundaries, never a Network."""
    o = observation(known, observed["boundary"], observed["inputs"])
    b, u = o["boundary"], o["inputs"]
    intensity = np.zeros_like(b)
    diagnostics = []
    for i, model in enumerate(known.models):
        counts.replay_calls_attempted += 1
        counts.replay_cell_steps_requested += len(u)
        result = advance(model, begin(model, b[0, i]), b[1:, i])
        counts.replay_cell_steps_completed += len(u)
        intensity[1:, i] = result.intensity
        diagnostics.append(result.diagnostics)
    mb = np.tanh((b[:-1] - known.anchors) / known.scales)
    mj = intensity[:-1] / (1.0 + intensity[:-1])
    return {"features": np.column_stack((mb, mj, u, np.ones(len(u)))),
            "intensity": intensity, "diagnostics": diagnostics}


def forward(known, vector, inputs, counts, record=False):
    network = make_network(known, vector)
    u = np.asarray(inputs, dtype=float)
    counts.network_calls_attempted += 1
    counts.network_cell_steps_requested += len(u) * known.cells
    result = rollout(network, initial(network, known.initial_boundary), u, record=record)
    counts.network_cell_steps_completed += len(u) * known.cells
    return result

