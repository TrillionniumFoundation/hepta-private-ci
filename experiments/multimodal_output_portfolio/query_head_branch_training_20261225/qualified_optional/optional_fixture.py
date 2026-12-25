"""Fixed synthetic fixture and seven predetermined directions; no datasets."""
import numpy as np
from optional_dependencies import MISSING
from qualification_fixture import fixture as original_fixture


def fixture():
    p, observed, mean, prior, channel, support = original_fixture()
    gate = {"gate_w": .23*np.cos(np.arange(15)*.37+.2), "gate_b": np.array([-.17])}
    return p, gate, observed, mean, prior, channel, support


def directions(values, gate, observed):
    combined = {**values, **gate}
    groups = (("gate_w",), ("gate_b",), ("body", "adapter"), ("encoder_w", "encoder_b"),
              ("driver_raw", "belief_driver"), ("head_w", "head_b"), ())
    result = []
    for index, group in enumerate(groups):
        direction = {name: np.zeros_like(value) for name, value in combined.items()}
        inputs = np.zeros_like(observed)
        for name in group:
            direction[name][:] = np.cos(np.arange(combined[name].size).reshape(combined[name].shape)*.31+.17*index)
        if not group:
            inputs[:] = np.cos(np.arange(observed.size).reshape(observed.shape)*.29+.3)
            inputs[:, MISSING] = 0
        norm = np.sqrt(sum(np.sum(value**2) for value in direction.values())+np.sum(inputs**2))
        result.append(("+".join(group) if group else "observed",
                       {name: value/norm for name, value in direction.items()}, inputs/norm))
    return result


def pairing(gradient, input_gradient, direction):
    return float(sum(np.sum(gradient[name]*direction[1][name]) for name in gradient)
                 +np.sum(input_gradient*direction[2]))

