"""Fixed fixtures and scalar objectives for the stream qualification."""

import json
from pathlib import Path

import numpy as np

from .state import StreamModel, StreamProfile

PROTOCOL = json.loads(Path(__file__).with_name("protocol_v1.json").read_text())
PHYSICAL = ("initial_margin", "reset_margin", "drift", "sigma")


def fixture(case):
    n = case["steps"]
    t = np.arange(n + 1, dtype=float) / n
    b = np.full(n + 1, .08)
    if case["kind"] == "hump":
        b += .025 * np.sin(2 * np.pi * t) + .012 * t
    elif case["kind"] == "alternating":
        b += .008 * ((-1.0) ** np.arange(n + 1) - 1) + .015 * t
    p = StreamProfile(1 / n, case["refractory"], PROTOCOL["nodes"],
                      PROTOCOL["cutoff"], PROTOCOL["mass_tolerance"], PROTOCOL["max_steps"])
    return StreamModel(p, *PROTOCOL["physical"]), b


def cotangents(model, length):
    grid, weights = model.profile.quadrature.grid, model.profile.quadrature.weights
    return .1 * np.cos(np.arange(length) + .4), {
        "density": weights * np.sin(9 * grid),
        "queue": np.linspace(-.2, .3, model.profile.quadrature.delay_steps + 1),
        "count": .37, "boundary": -.41,
    }


def objective(result, upstream, terminal):
    s = result.state
    return float(result.intensity @ upstream + s.density @ terminal["density"]
                 + s.queue @ terminal["queue"] + s.count * terminal["count"]
                 + s.boundary * terminal["boundary"])


def pack_gradient(result):
    return np.concatenate(([result["state"]["boundary"]], result["boundary"],
                           [result["physical"][name] for name in PHYSICAL]))


def fd_pass(actual, reference):
    allowance = PROTOCOL["gradient_absolute_tolerance"] + PROTOCOL["gradient_relative_tolerance"] * abs(reference)
    return bool(np.all(abs(actual - reference) <= allowance))
