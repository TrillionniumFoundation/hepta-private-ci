"""Differentiate through the empirical smoothing map and re-use the complete generator replay."""

import numpy as np
import recursive_value as rv
import torch
from blend_rule import sample_weights
from policy_tree import FROM
from policy_tree import MENU as ORIGINAL

from soft_dispatch import COUNT, MENU, Trees

MODES = {"C": (0.0, 1 / 16), "T": (0.002, 0.0), "M": (0.002, 1 / 16), "U": (0.0, 1.0)}
SOLVER = Trees("cpu")
if tuple((m.cost, m.path, m.source) for m in ORIGINAL) != MENU:
    raise ValueError("action provenance differs")


def unpack(table):
    q = torch.tensor(table.q, dtype=torch.float64)
    p = torch.tensor(table.conditional, dtype=torch.float64)
    return q, p


def apply(law, u, temp, floor):
    tab = rv.estimate(law, u)
    q, p = unpack(tab)
    roots, grad, policy = SOLVER.solve(q, p, temp, floor)
    by_state = grad.numpy() / tab.conditional[:, :, None]
    mean = by_state.mean(1)
    weight = sample_weights(law.actor)
    w = weight[:, None] * (by_state[law.b, law.z] + rv.TAU * mean[law.b]) / (1 + rv.TAU)
    if (
        not np.isfinite(w).all()
        or (w / weight[:, None]).min() < 5 * floor / (16 * COUNT) - 1e-14
    ):
        raise ArithmeticError("lost terminal coverage")
    # Each of the four delivered fields gets a marginal action weight by provenance.
    counts = np.stack(
        [np.bincount(ids, weights=w.sum(0), minlength=5) for ids in FROM.T]
    )
    np.testing.assert_allclose(counts.sum(1), w.sum(), rtol=0, atol=1e-13)
    routing = policy.numpy()
    summary = {
        "soft": float(tab.p @ roots.numpy()),
        "min_mass": float(routing.min()),
        "min_scaled_weight": float((w / weight[:, None]).min()),
        "positive": int(np.count_nonzero(w)),
        "source_weight": counts.tolist(),
        "ancestral_buy_probability": float((tab.mass * (1.0 - routing[:, :, 0])).sum()),
    }
    return w, summary


def direct(law, u, temp, floor):
    # All observations and groups remain fixed while u carries the AD graph.
    z = torch.nn.functional.one_hot(torch.as_tensor(law.z), 4).to(u)
    z = (z + rv.TAU / 4) / (1 + rv.TAU)
    roots = torch.nn.functional.one_hot(torch.as_tensor(law.b), 4).to(u)
    incoming = torch.as_tensor(sample_weights(law.actor), dtype=u.dtype)
    weights = (incoming[:, None, None] * roots[:, :, None] * z[:, None, :]).reshape(
        len(u), 16
    )
    cell = weights.sum(0)
    q = ((weights.T @ u) / cell[:, None]).reshape(4, 4, COUNT)
    mass = cell.reshape(4, 4)
    p = mass / mass.sum(1, keepdim=True)
    return torch.dot(mass.sum(1), SOLVER.fold(q, p, temp, floor))
