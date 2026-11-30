"""Propose rational coordinates for an invariant zero-input tail."""
import argparse
import json
from pathlib import Path

import numpy as np

from search import FloatCell


def step(cell, state):
    p, signal = state[:12], state[12]
    f = 1-p.sum()
    wall = np.log1p(cell.wall_gain*signal)
    e, put = np.tanh(((cell.quotes+signal*cell.slopes)@p)/20)
    new_s = np.tanh(.1*wall+.25*f)
    new_wall = np.log1p(cell.wall_gain*new_s)
    drift = cell.base-.7*new_s+cell.gain*(e*(.3-cell.grid@p/p.sum())-put)+4*(wall-new_wall)
    transition, _ = cell.transport(drift)
    return np.r_[p@transition[:, 1:]+f*cell.reset, new_s]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    cell = FloatCell()
    center = np.r_[cell.reset, 0.]
    for _ in range(600):
        center = step(cell, center)
    h = 1e-6
    jac = np.stack([(step(cell, center+h*u)-step(cell, center-h*u))/(2*h)
                    for u in np.eye(13)], axis=1)
    values, vectors = np.linalg.eig(jac)
    columns = []
    for j, value in enumerate(values):
        if value.imag == 0:
            columns.append(vectors[:, j].real)
        elif value.imag > 0:
            columns.extend((vectors[:, j].real, vectors[:, j].imag))
    basis = np.stack(columns, axis=1)
    input_norm = np.linalg.norm(np.linalg.solve(basis, jac@basis), np.inf)
    print("spectral radius", np.max(abs(values)), "modal norm", input_norm,
          "basis cond", np.linalg.cond(basis), "signal row L1", sum(abs(basis[-1])))
    data = dict(center=[repr(float(v)) for v in center],
                basis=[[repr(float(v)) for v in row] for row in basis],
                radius="1e-8", entry_frame=208)
    args.output.write_text(json.dumps(data, indent=2)+"\n")


if __name__ == "__main__":
    main()
