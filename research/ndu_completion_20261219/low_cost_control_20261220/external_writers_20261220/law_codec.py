"""Lossless shared payload representation for the frozen 320-leaf law."""
import numpy as np

from contract import ARMS, require
from frozen_generator import terminal_layout, ROUTES, SLICES, BUDGET
from linear_actor import terminal_mass, route_macs

PAYLOAD = ("p0", "pt", "pit", "image0", "image_i", "image_ti")
NODES = ("x0", "xt", "xi")


def pack(tree, probabilities, ids, observed_pixels):
    arrays = {name: tree[name] for name in PAYLOAD}
    arrays["image0"] = tree["image0"][:, 0, :].copy()
    require(np.array_equal(tree["image0"], np.broadcast_to(
        arrays["image0"][:, None, :], tree["image0"].shape)), "Initial image is not shared")
    arrays.update(id=ids, observed_pixels=observed_pixels)
    for arm in ARMS:
        for node, probability in zip(NODES, probabilities[arm]):
            arrays[f"action::{arm}::{node}"] = probability
    restored = unpack(arrays)
    reference = terminal_layout(tree)
    require(all(np.array_equal(restored[name], reference[name])
                for name in ("base_mass", "image", "token")), "Lossless payload reconstruction failed")
    return arrays


def unpack(arrays):
    n = len(arrays["id"])
    shapes = dict(p0=(n, 10), pt=(n, 10, 10), pit=(n, 10, 10),
                  image0=(n, 64), image_i=(n, 10, 64), image_ti=(n, 10, 10, 64))
    for key, shape in shapes.items():
        value = arrays[key]
        require(value.shape == shape and value.dtype == np.float64
                and np.isfinite(value).all() and np.all((value >= 0) & (value <= 1)),
                "Invalid F64 payload: " + key)
    for key in ("p0", "pt", "pit"):
        require(np.allclose(arrays[key].sum(-1), 1, atol=2e-14, rtol=0), "Invalid generator law")
    tree = {key: arrays[key] for key in PAYLOAD}
    tree["image0"] = np.broadcast_to(arrays["image0"][:, None, :], (n, 10, 64))
    tree["token0"] = np.broadcast_to(np.arange(10), (n, 10))
    tree["token1"] = np.broadcast_to(np.arange(10), (n, 10, 10))
    law = terminal_layout(tree)
    law.update(id=arrays["id"], observed_pixels=arrays["observed_pixels"])
    node_shapes = ((n, 10, 3), (n, 10, 10, 3), (n, 10, 3))
    for arm in ARMS:
        probabilities = [arrays[f"action::{arm}::{key}"] for key in NODES]
        for p, shape, legal in zip(probabilities, node_shapes, ([1, 1, 1], [1, 0, 1], [1, 1, 0])):
            require(p.shape == shape and p.dtype == np.float64 and np.isin(p, (0, 1)).all()
                    and np.all(p.sum(-1) == 1) and np.all(p[..., np.logical_not(legal)] == 0),
                    "Frozen greedy policy is not a legal one-hot law")
        name = arm + "_greedy"
        law["mass::" + name] = terminal_mass(tree, probabilities)
        law["macs::" + name] = route_macs(1536 if arm == "original" else 288)
    for route, section in zip(ROUTES, SLICES):
        name = "static_" + (route or "STOP")
        mass = np.zeros_like(law["base_mass"])
        mass[:, section] = law["base_mass"][:, section]
        law["mass::" + name], law["macs::" + name] = mass, route_macs(0)
    for key, value in law.items():
        if key.startswith("mass::"):
            require(np.isfinite(value).all() and np.all(value >= 0)
                    and np.allclose(value.sum(1), 1, atol=2e-14, rtol=0), "Invalid terminal mass")
        if key.startswith("macs::"):
            require(np.all((value >= 0) & (value <= BUDGET)), "Invalid terminal budget")
    return law
