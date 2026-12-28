"""Fixed fixtures and signed objectives for network qualification."""

import numpy as np

from streaming_renewal.state import StreamProfile, StreamModel
from .model import Network, initial, rollout

NAMES = ("boundary_weights", "flux_weights", "input_weights", "bias")


def fixture(protocol, steps):
    p = StreamProfile(protocol["horizon"] / steps, protocol["refractory"],
                      protocol["nodes"], protocol["cutoff"],
                      protocol["mass_tolerance"], max_steps=64)
    models = tuple(StreamModel(p, *row) for row in protocol["physical"])
    net = Network(models, **{key: protocol[key] for key in
                  (*NAMES, "velocity", "anchors", "scales")})
    t = (np.arange(steps) + 0.5) / steps
    u = np.column_stack((np.sin(2 * np.pi * t), 0.4 * np.cos(4 * np.pi * t) + 0.2))
    return net, np.array(protocol["initial_boundary"]), u


def cotangents(net, steps):
    q = net.models[0].profile.quadrature
    upstream = np.column_stack((0.1 * np.cos(np.arange(steps) + 0.4),
                                -0.07 * np.sin(np.arange(steps) + 0.2)))
    terminal = [{"density": q.weights * np.sin((7 + i) * q.grid),
                 "queue": np.linspace(-0.2, 0.3, q.delay_steps + 1) * (1 + i * 0.3),
                 "count": 0.37 - 0.1 * i, "boundary": -0.41 + 0.2 * i}
                for i in range(len(net.models))]
    return upstream, terminal


def objective(result, upstream, terminal):
    value = np.sum(result["intensity"] * upstream)
    for state, weight in zip(result["state"].cells, terminal):
        value += state.density @ weight["density"] + state.queue @ weight["queue"]
        value += state.count * weight["count"] + state.boundary * weight["boundary"]
    return float(value)


def pack(net, b, u):
    physical = [[getattr(m, k) for k in ("initial_margin", "reset_margin", "drift", "sigma")]
                for m in net.models]
    return np.concatenate([*(getattr(net, k).ravel() for k in NAMES),
                           np.asarray(physical).ravel(), b.ravel(), u.ravel()])


def unpack(template, vector, steps):
    offset, arrays = 0, {}
    for name in NAMES:
        shape = getattr(template, name).shape
        size = int(np.prod(shape))
        arrays[name] = vector[offset:offset + size].reshape(shape)
        offset += size
    c = len(template.models)
    physics = vector[offset:offset + 4 * c].reshape(c, 4)
    offset += 4 * c
    models = tuple(StreamModel(template.models[0].profile, *row) for row in physics)
    net = Network(models, **arrays, velocity=template.velocity,
                  anchors=template.anchors, scales=template.scales)
    return net, vector[offset:offset + c], vector[offset + c:].reshape(steps, -1)


def pack_gradient(gradient):
    return np.concatenate([*(gradient["controller"][k].ravel() for k in NAMES),
                           gradient["physical"].ravel(),
                           [s["boundary"] for s in gradient["state"]],
                           gradient["inputs"].ravel()])


def score(template, vector, steps, upstream, terminal):
    net, b, u = unpack(template, vector, steps)
    return objective(rollout(net, initial(net, b), u), upstream, terminal)
