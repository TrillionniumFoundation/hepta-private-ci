"""Compile a four-regime two-phase event law into editable recurrent projective weights.

The inference object contains only the initial state, two transition matrices and
a success readout. It uses neither the 256-row reference bank nor its labels.
"""
from dataclasses import dataclass
from pathlib import Path
import json
import math

import numpy as np

# Prior, calm failure rate, burst failure rate, equilibrium burst mass, in permille.
# Retained specification from hepta-private-ci @335f1c39ec187bbcc98dc115cf838c8c0345f0c1,
# tools/hcsn/causal_blind_grid_20261229/verify_grid.py, function forecast.
MODES = ((550, 2, 450, 10), (300, 20, 800, 100), (100, 150, 850, 500), (50, 650, 998, 990))
HERE = Path(__file__).resolve().parent
WEIGHTS = HERE / "MODE4_WEIGHTS.json"


def simplex(mass):
    denom = mass.sum(axis=-1, keepdims=True)
    if not np.isfinite(denom).all() or (denom <= 0).any() or (mass < 0).any():
        raise ValueError("undefined posterior mass")
    return mass / denom


@dataclass(frozen=True)
class Projective:
    initial: np.ndarray
    transition: np.ndarray
    success: np.ndarray

    def __post_init__(self):
        for a, shape in zip((self.initial, self.transition, self.success), ((8,), (2, 8, 8), (8,))):
            if a.shape != shape or not np.isfinite(a).all() or np.min(a)<0 or np.max(a)>1:
                raise ValueError("bad numerical profile")
            a.flags.writeable = False
        if abs(self.initial.sum() - 1) > 1e-13:
            raise ValueError("bad initial state")

    def forward(self, bits):
        state = self.initial
        for s in bits:
            if type(s) is not int or s not in (0, 1):
                raise ValueError("binary event expected")
            state = simplex(self.transition[s] @ state)
        return float(self.success @ state)

    def tree(self, depth):
        if type(depth) is not int or not 0 <= depth <= 16:
            raise ValueError("tree depth out of test profile")
        states = self.initial.reshape(1, -1)
        for _ in range(depth):
            left, right = (states @ block.T for block in self.transition)
            states = simplex(np.stack((left,right), axis=1).reshape(-1, 8))
        return states

    def serial(self):
        return {k: v.tolist() for k, v in vars(self).items()}


def compile_law(persistence):
    if not math.isfinite(persistence) or not 0 <= persistence <= 1:
        raise ValueError("invalid retention")
    initial, transition, success = np.zeros(8), np.zeros((2,8,8)), np.zeros(8)
    for j, (mass, lo, hi, x) in enumerate(MODES):
        k = slice(2*j, 2*j+2)
        pi = np.array([1000-x, x], dtype=float) / 1000
        initial[k] = mass * pi / 1000
        fail = np.array([lo, hi], dtype=float) / 1000
        success[k] = 1 - fail
        # Exact unit interval of a two-phase flow with equilibrium pi.
        propagate = persistence * np.eye(2) + (1-persistence)*pi[:, None]
        transition[0, k, k] = propagate * fail[None,:]
        transition[1, k, k] = propagate * (1-fail)[None,:]
    return Projective(initial, transition, success)


def serialize():
    return {"schema":"hepta.research.mode4.projective.v1",
            "before":compile_law(0.).serial(), "after":compile_law(.75).serial()}


def load_weights():
    payload = json.loads(WEIGHTS.read_bytes())
    if payload != serialize():
        raise ValueError("materialized weights disagree with the retained profile")
    return tuple(Projective(**{k:np.asarray(v,dtype=float) for k,v in payload[stage].items()})
                 for stage in ("before", "after"))


if __name__ == "__main__":
    with WEIGHTS.open("x") as f:
        json.dump(serialize(), f, allow_nan=False, indent=2)
        f.write("\n")
