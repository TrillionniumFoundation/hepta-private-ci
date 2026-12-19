"""Positive weighted-density projection and a read-only saved-array qualification.

Weights define a finite measure. This is not a continuous-domain integration
routine, nor a replacement for the affine positive-cohort density formula.
"""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


def _validate(density, weights, mass):
    q, w = np.asarray(density, dtype=float), np.asarray(weights, dtype=float)
    if (q.ndim != 1 or w.shape != q.shape or not np.isfinite(q).all()
            or not np.isfinite(w).all() or np.any(w <= 0)
            or not np.isfinite(mass) or mass <= 0):
        raise ValueError("finite density, positive finite weights and target mass required")
    return q, w


def project(density, weights, mass, *, min_positive_mass=1e-12):
    q, w = _validate(density, weights, mass)
    if not np.isfinite(min_positive_mass) or min_positive_mass <= 0:
        raise ValueError("a positive finite denominator threshold is required")
    positive = np.maximum(q, 0)
    a = float(w @ positive)
    if a < min_positive_mass:
        raise ValueError("positive mass below declared normalization domain")
    negative = float(w @ np.maximum(-q, 0))
    p = mass/a*positive
    return p, {"positive_mass": a, "negative_mass": negative,
               "input_mass": float(w @ q), "target_mass": float(mass),
               "correction_l1": float(w @ abs(p-q)),
               "correction_identity": negative+abs(mass-a),
               "output_mass_defect": float(w @ p-mass)}


def jvp(density, weights, mass, direction, mass_direction=0.0,
        *, min_positive_mass=1e-12):
    q, w = _validate(density, weights, mass)
    d = np.asarray(direction, dtype=float)
    if d.shape != q.shape or not np.isfinite(d).all() or not np.isfinite(mass_direction):
        raise ValueError("finite direction with the density shape required")
    if np.any(q == 0):
        raise ValueError("ordinary derivative not exposed at zero-valued input coordinates")
    _, diag = project(q, w, mass, min_positive_mass=min_positive_mass)
    a, positive = diag["positive_mass"], np.maximum(q, 0)
    dpositive = (q > 0)*d
    da = float(w @ dpositive)
    return mass/a*dpositive+(mass_direction/a-mass*da/a**2)*positive


def _weights(x):
    if np.any(np.diff(x) <= 0):
        raise ValueError("strictly increasing saved positions required")
    width = np.diff(x)
    return np.r_[width[0]/2, (width[:-1]+width[1:])/2, width[-1]/2]


def _hash(paths, root):
    return {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in paths}


def _write(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False)+"\n")


def qualify(output):
    here = Path(__file__).resolve().parent
    source = here/"reset_results/run_v2"
    paths = [source/f"affine_{i}{extension}" for i in (0, 1) for extension in (".json", ".npz")]
    paths += [Path(__file__), here/"PROBABILITY_RECONSTRUCTION_ZH.md"]
    output.mkdir(parents=True, exist_ok=False)
    protocol = {"source": "reset_results/run_v2 saved affine arrays only",
                "grids": [16, 32, 64, 128], "seed": 20261219,
                "weights": "positive nonuniform trapezoid weights on saved finite query interval",
                "primary_target": "same quadrature of saved reference density",
                "negative_control_target": "continuous reference active mass reconstructed from saved mass/error",
                "fd_steps": [1e-4, 5e-5], "fd_abs_tolerance": 2e-8,
                "inequality_absolute_slack": 2e-14,
                "scope": "finite positive-weight measure; no claim about unobserved tail or continuous negative mass"}
    before = _hash(paths, here)
    _write(output/"protocol.json", protocol)
    _write(output/"sources_before.json", before)
    rng, records, saved = np.random.default_rng(protocol["seed"]), [], {}
    for case in (0, 1):
        metadata = json.loads((source/f"affine_{case}.json").read_text())
        with np.load(source/f"affine_{case}.npz") as data:
            y, reference = data["positions_relative"], data["reference"]
            weights = _weights(y)
            grid_mass = float(weights @ reference)
            continuous_masses = [row["active_mass"]-row["active_mass_error"] for row in metadata["rows"]]
            continuous_mass = continuous_masses[0]
            if max(abs(m-continuous_mass) for m in continuous_masses) > 1e-14:
                raise ArithmeticError("saved continuous reference masses are inconsistent")
            for n in protocol["grids"]:
                q = data[f"density_{n}"]
                projected, diag = project(q, weights, grid_mass)
                original_error = float(weights @ abs(q-reference))
                error = float(weights @ abs(projected-reference))
                refined_bound = original_error-diag["negative_mass"]+abs(grid_mass-diag["positive_mass"])
                continuous_projected, continuous_diag = project(q, weights, continuous_mass)
                continuous_error = float(weights @ abs(continuous_projected-reference))
                direction = abs(q)*rng.normal(size=len(q))
                mass_direction = .03*grid_mass
                derivative = jvp(q, weights, grid_mass, direction, mass_direction)
                fd = []
                for eps in protocol["fd_steps"]:
                    plus = project(q+eps*direction, weights, grid_mass+eps*mass_direction)[0]
                    minus = project(q-eps*direction, weights, grid_mass-eps*mass_direction)[0]
                    fd.append(float(max(abs((plus-minus)/(2*eps)-derivative))))
                passed = (error <= refined_bound+2e-14 and error <= 2*original_error+2e-14
                          and abs(diag["correction_l1"]-diag["correction_identity"]) <= 2e-14
                          and abs(diag["output_mass_defect"]) <= 2e-14
                          and np.all(projected >= 0) and max(fd) <= 2e-8
                          and abs(float(weights @ derivative)-mass_direction) <= 2e-14
                          and continuous_error <= 2*original_error+abs(continuous_mass-grid_mass)+2e-14)
                records.append({"case": case, "n": n, "passed": bool(passed), **diag,
                    "input_weighted_l1_error": original_error, "projected_weighted_l1_error": error,
                    "refined_bound": refined_bound, "twice_input_error": 2*original_error,
                    "fd_max_abs_errors": fd,
                    "mass_direction_defect": float(weights @ derivative)-mass_direction,
                    "continuous_mass_control": {"target_mass": continuous_mass,
                        "target_minus_grid_reference_mass": continuous_mass-grid_mass,
                        "weighted_l1_error": continuous_error,
                        "correction_l1": continuous_diag["correction_l1"],
                        "bound_with_mass_mismatch": 2*original_error+abs(continuous_mass-grid_mass)}})
                saved[f"case_{case}_n_{n}"] = projected
    # A single input at exactly zero has different one-sided derivatives.
    q, w, d = np.array([0., 1.]), np.ones(2), np.array([1., 0.])
    refused = False
    try:
        jvp(q, w, 1., d)
    except ValueError:
        refused = True
    eps = 1e-6
    base = project(q, w, 1.)[0]
    right = (project(q+eps*d, w, 1.)[0]-base)/eps
    left = (base-project(q-eps*d, w, 1.)[0])/eps
    zero_control = {"ordinary_jvp_refused": refused, "right_derivative": right.tolist(),
                    "left_derivative": left.tolist(), "passed": bool(refused and max(abs(right-left)) > .9)}
    after = _hash(paths, here)
    _write(output/"sources_after.json", after)
    np.savez_compressed(output/"projected_nodes.npz", **saved)
    _write(output/"summary.json", {"passed": all(r["passed"] for r in records) and zero_control["passed"] and before == after,
          "unchanged_inputs_and_sources": before == after, "records": records, "zero_control": zero_control,
          "scope": protocol["scope"]})
    print("passed", all(r["passed"] for r in records) and zero_control["passed"] and before == after)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    qualify(parser.parse_args().out)
