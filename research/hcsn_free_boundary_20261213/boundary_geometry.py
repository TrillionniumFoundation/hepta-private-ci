"""Recompute local geometry from a pinned, unmodified research source.

This verifies numerical instances of the local statements in THEORY_AND_DECISION;
it does not prove global oscillation, all-domain conditioning or task advantage.
"""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np


SOURCE_COMMIT = "1936e7e39c4f7ad82e2cb064086b5a04b290747d"
SOURCE_SUBDIR = "experiments/hcsn_rollover_flow"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("choose a new receipt path")
    source = args.source.resolve(strict=True)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source, text=True).strip()
    dirty = subprocess.check_output(
        ["git", "status", "--porcelain", "--", SOURCE_SUBDIR + "/theory"], cwd=source, text=True
    )
    if commit != SOURCE_COMMIT or dirty:
        raise ValueError("require pinned, unchanged theory source")
    package = source / SOURCE_SUBDIR
    sys.path.insert(0, str(package))
    from theory.contact import contact_channels, debt, match

    model = match()
    x = np.array([-1e-8, 0.0, 1e-8, 0.001, 0.1])
    a, risk, ax, rx = contact_channels(model, x)
    raw = model.raw(x)
    transformed_fx = 2 * (1 - raw[2]) * raw[3]
    _, _, no_default = debt(model, x)
    recovery = model.alpha * model.B
    expected_rx = -recovery / no_default
    if abs(rx[1] - expected_rx) > 1e-12 or ax[1] != 0 or transformed_fx[1] != 0:
        raise AssertionError("boundary channel identities failed")
    if max(abs(rx[:3] - expected_rx)) > 1e-6:
        raise AssertionError("two-sided numerical risk slope did not approach smooth contact")
    c, epsilon, gain = 0.7, 0.12, 1.5
    k = 1 + c * a[-1] / (1 + a[-1])
    jacobian = np.array([[-k - gain * rx[-1], 1.0], [epsilon * gain * rx[-1], -epsilon]])
    if abs(np.linalg.det(jacobian) - epsilon * k) > 1e-12:
        raise AssertionError("local Jacobian determinant identity failed")
    report = {
        "status": "pass",
        "source_commit": commit,
        "source_sha256": {name: hashlib.sha256((package / "theory" / name).read_bytes()).hexdigest()
                          for name in ("hx.py", "contact.py")},
        "boundary": float(model.B), "alpha": float(model.alpha),
        "aggregate_no_default": float(no_default),
        "x": x.tolist(),
        "A": a.tolist(), "R": risk.tolist(), "A_x": ax.tolist(), "R_x": rx.tolist(),
        "transformed_first_hit_R_x": transformed_fx.tolist(),
        "boundary_embedding_squared_sensitivity": float(rx[1] ** 2),
        "explicit_flow_equilibrium": {
            "b": 0.1, "c": c, "epsilon": epsilon, "gain": gain,
            "K": float(k), "candidate_Hopf_gain": float((k + epsilon) / (-rx[-1])),
            "trace": float(np.trace(jacobian)), "determinant": float(np.linalg.det(jacobian)),
            "eigenvalues_real": np.linalg.eigvals(jacobian).real.tolist(),
            "eigenvalues_imag": np.linalg.eigvals(jacobian).imag.tolist(),
        },
        "scope": "local geometry and linearized stability; no global cycle, network or speed claim",
    }
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
