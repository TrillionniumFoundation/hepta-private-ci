"""A finite-grid population network with explicit, simultaneous feedback."""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from streaming_renewal.state import StreamModel, begin, checkpoint, restore
from streaming_renewal.transition import advance


def _array(value, shape, name):
    value = np.array(value, dtype=float, copy=True)
    if value.shape != shape or not np.isfinite(value).all():
        raise ValueError(f"{name} requires finite values with shape {shape}")
    value.setflags(write=False)
    return value


@dataclass(frozen=True)
class Network:
    models: tuple
    boundary_weights: np.ndarray
    flux_weights: np.ndarray
    input_weights: np.ndarray
    bias: np.ndarray
    velocity: np.ndarray
    anchors: np.ndarray
    scales: np.ndarray

    def __post_init__(self):
        models = tuple(self.models)
        c = len(models)
        if not c or not all(isinstance(m, StreamModel) for m in models):
            raise ValueError("nonempty StreamModel population tuple required")
        if any(m.profile.contract() != models[0].profile.contract() for m in models):
            raise ValueError("a shared temporal and quadrature profile is required")
        object.__setattr__(self, "models", models)
        u = np.asarray(self.input_weights)
        if u.ndim != 2 or u.shape[0] != c or u.shape[1] < 1:
            raise ValueError("input matrix must have shape (cells, input channels)")
        for name, shape in (("boundary_weights", (c, c)), ("flux_weights", (c, c)),
                            ("input_weights", u.shape), ("bias", (c,)),
                            ("velocity", (c,)), ("anchors", (c,)), ("scales", (c,))):
            object.__setattr__(self, name, _array(getattr(self, name), shape, name))
        if np.any(self.velocity <= 0) or np.any(self.scales <= 0):
            raise ValueError("velocity bounds and boundary scales must be positive")

    @property
    def identity(self):
        body = {name: getattr(self, name).tolist() for name in (
            "boundary_weights", "flux_weights", "input_weights", "bias",
            "velocity", "anchors", "scales")}
        body["models"] = [m.model_id for m in self.models]
        body["schema"] = "hcsn-causal-boundary-flux-v1"
        body["forward_source"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        return hashlib.sha256(json.dumps(body, sort_keys=True, allow_nan=False,
                                         separators=(",", ":")).encode()).hexdigest()


@dataclass(frozen=True)
class NetworkState:
    network_id: str
    cells: tuple


@dataclass(frozen=True)
class NetworkTape:
    network: Network
    initial: NetworkState
    final: NetworkState
    inputs: np.ndarray
    steps: tuple


def initial(network, boundary):
    heights = _array(boundary, (len(network.models),), "initial boundary")
    return NetworkState(network.identity, tuple(begin(m, b)
                        for m, b in zip(network.models, heights)))


def _validate_state(network, state):
    if (not isinstance(state, NetworkState) or state.network_id != network.identity
            or len(state.cells) != len(network.models)
            or len({s.step for s in state.cells}) != 1):
        raise ValueError("synchronized state bound to this network is required")


def rollout(network, state, inputs, record=False):
    """Use old-state messages for every cell; only then advance all populations."""
    _validate_state(network, state)
    inputs = np.array(inputs, dtype=float, copy=True)
    if (inputs.ndim != 2 or not len(inputs)
            or inputs.shape[1] != network.input_weights.shape[1]
            or not np.isfinite(inputs).all() or type(record) is not bool):
        raise ValueError("finite nonempty input sequence and explicit recording flag required")
    p, c = network.models[0].profile, len(network.models)
    if state.cells[0].step + len(inputs) > p.max_steps:
        raise ValueError("network rollout exceeds the profile horizon")
    current, tapes = state, []
    intensity, heights = np.empty((len(inputs), c)), np.empty((len(inputs), c))
    for n, u in enumerate(inputs):
        b = np.array([s.boundary for s in current.cells])
        j = np.array([s.queue[-1] for s in current.cells])
        boundary_message = np.tanh((b - network.anchors) / network.scales)
        flux_message = j / (1.0 + j)
        drive = (network.bias + network.boundary_weights @ boundary_message
                 + network.flux_weights @ flux_message + network.input_weights @ u)
        next_b = b + p.dt * network.velocity * np.tanh(drive)
        results = [advance(m, s, [height], record=record)
                   for m, s, height in zip(network.models, current.cells, next_b)]
        current = NetworkState(network.identity, tuple(r.state for r in results))
        intensity[n] = [r.intensity[0] for r in results]
        heights[n] = next_b
        if record:
            tapes.append(tuple(r.tape for r in results))
    for value in (inputs, intensity, heights):
        value.setflags(write=False)
    tape = NetworkTape(network, state, current, inputs, tuple(tapes)) if record else None
    return {"state": current, "intensity": intensity, "boundary": heights, "tape": tape}


def save(network, state):
    _validate_state(network, state)
    return json.dumps({"schema": "hcsn-network-checkpoint-v1", "network": network.identity,
                       "cells": [checkpoint(m, s) for m, s in zip(network.models, state.cells)]},
                      sort_keys=True, allow_nan=False, separators=(",", ":"))


def resume(network, payload):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate checkpoint field")
            result[key] = value
        return result
    data = json.loads(payload, object_pairs_hook=unique)
    if (not isinstance(data, dict) or set(data) != {"schema", "network", "cells"}
            or data["schema"] != "hcsn-network-checkpoint-v1"
            or data["network"] != network.identity or not isinstance(data["cells"], list)
            or len(data["cells"]) != len(network.models)):
        raise ValueError("checkpoint controller identity or schema mismatch")
    state = NetworkState(network.identity, tuple(restore(m, raw)
                         for m, raw in zip(network.models, data["cells"])))
    _validate_state(network, state)
    return state
