"""Exploratory cell-regime diagnostic, independent of task labels and fitting.

The two force families are compared under the existing discrete state law.
This is not a trained-network accuracy or performance benchmark. The tiny
constant-input probe was first inspected interactively and then archived here;
the saved execution is a reproduction of that exploratory probe.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np
import scipy


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.repo.resolve()
    source = root / "qualification/hcsn_continuation_20261205/dynamic_network"
    sys.path.insert(0, str(source))
    from model import Network, reference, DT

    started = time.perf_counter()
    rows, forces = [], []
    for arm in ("hcsn", "generic_force"):
        network = Network(arm)
        x, force = network.geo["x"], network.geo["force"]
        forces.append({"arm": arm, "force_min": float(force.min()),
                       "force_minimum_x": float(x[force.argmin()]),
                       "force_left": float(force[0]), "force_right": float(force[-1])})
        for drive in (-30., 0., 30.):
            state = network.initial(1)
            events = np.zeros(8)
            mass_error, minimum = 0., 0.
            for _ in range(40):
                state, _ = network.step(state, np.full((1, 8), drive))
                events += state[0, :, -1]
                mass_error = max(mass_error, float(np.max(abs(state.sum(-1)-1))))
                minimum = min(minimum, float(state.min()))
            rows.append({"arm": arm, "drive": drive,
                         "physical_I": reference.REFERENCE-reference.DIFFUSION/reference.TOP*drive,
                         "first_cell_expected_events": float(events[0]),
                         "first_cell_refractory_mass": float(state[0, 0, -2:].sum()),
                         "first_cell_active_mean_unnormalized": float(state[0, 0, :26]@x),
                         "all_cells_identical": bool(np.array_equal(state[0], np.repeat(state[0, :1], 8, axis=0))),
                         "mass_error_all_steps": mass_error, "minimum_state_all_steps": minimum})
    result = {"recorded_at_utc": datetime.now(timezone.utc).isoformat(),
              "scope": "exploratory fixed-drive single-cell regimes; no task labels, fitting or candidate selection",
              "source_commit": "951e6f06b6b5a0595a3714df7767426f8e71c546",
              "source_sha256": {"model.py": digest(source/"model.py"),
                                "dynamic_flux_qualification/study.py": digest(root/"qualification/hcsn_reset_identification_20261204/dynamic_flux_qualification/study.py"),
                                "this_diagnostic.py": digest(Path(__file__))},
              "python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
              "grid": 26, "queue_slots": 2, "dt": DT, "steps": 40,
              "physical_horizon": 40*DT, "hidden_updates": 0,
              "fixed_drive_bypasses_neural_feedback": True,
              "forces": forces, "rows": rows,
              "wall_seconds_after_imports": time.perf_counter()-started}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
