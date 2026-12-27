"""Verify the boundary-only two-step population representation construction.

Uses the strict boundary_only wrapper over the frozen two-cell flow. Sample
input enters only source b0; local u is constant across samples for each ridge.
This is an identity/gradient check, not an approximation or task benchmark.
"""

import argparse
import copy
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import time

import numpy as np


ROOT = Path(__file__).resolve().parent
FROZEN = ROOT.parent / "hcsn_audit_20261219/causal_population_completion_v1"


def load_flow():
    spec = importlib.util.spec_from_file_location(
        "hcsn_representation_boundary_only", ROOT / "boundary_only.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fixture(weight, bias, sample, steps=2):
    cell = {
        "nodes": 4, "queue_length": 1, "spacing": 0.25, "step": 1 / 128,
        "diffusion": 0.5, "minimum_speed": 0.2, "maximum_speed": 0.8,
        "feature_decay": 2.0, "feature_gain": 1.0,
        "weight_call": 0.4, "weight_risk": 0.7,
        "reset_distribution": np.array([0.0, 0.0, 1.0, 0.0]),
    }
    hidden = dict(cell, queue_length=3)
    # The source block has five states; the hidden block has seven.
    L = np.zeros((2, 12))
    L[0, 1] = L[1, 6] = 1.0
    readout = 0.5
    base_rate = cell["diffusion"] ** 2 / (2 * cell["spacing"] ** 2)
    base_rate += cell["minimum_speed"] / cell["spacing"]
    beta = -readout * cell["step"] * base_rate
    kappa = readout * cell["step"] * (
        cell["maximum_speed"] - cell["minimum_speed"]
    ) / cell["spacing"]
    config = {
        "cells": [cell, hidden], "L": L, "W": np.array([[0., 0.], [weight, 0.]]),
        "Z": np.zeros((2, 2)), "H": np.diag([readout, readout]),
        "B": np.eye(2), "alpha": 0.25, "beta": np.full(2, beta),
        "filter_eta_limit": 1.0, "readout_owners": [0, 1],
    }
    # Node j=3, with lower neighbor j-1=2; it is not the top endpoint.
    x0 = np.zeros(12)
    x0[2] = x0[7] = 1.0
    coordinate = cell["feature_decay"] * 3 * cell["spacing"]
    call = cell["feature_gain"] / cell["feature_decay"] * (
        math.expm1(-coordinate) + coordinate
    )
    risk = (1 + coordinate) * math.exp(-coordinate)
    offset = cell["weight_risk"] * risk - cell["weight_call"] * call
    u = np.tile([0.0, bias - offset], (steps, 1))
    return config, u, x0, np.array([sample, 0.]), kappa


def identity(path):
    data = path.read_bytes()
    return {"path": str(path.relative_to(ROOT.parent.parent)), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}


def verify():
    started = time.perf_counter()
    flow = load_flow()
    rows, checks, failures = [], [], []

    def check(name, error, tolerance, **extra):
        passed = bool(math.isfinite(error) and error <= tolerance)
        item = {"name": name, "error": float(error), "tolerance": tolerance,
                "passed": passed, **extra}
        checks.append(item)
        if not passed:
            failures.append(item)

    weights = [-9.0, -2.0, 0.0, 1.5, 8.0]
    biases = [-0.7, 0.3, 1.0]
    samples = [-1.0, -0.75, -0.25, 0.0, 0.125, 0.5, 1.0]
    for weight in weights:
        for bias in biases:
            for sample in samples:
                config, u, x0, b0, kappa = fixture(weight, bias, sample)
                trace = flow.forward(config, u, x0, b0)
                argument = weight * sample + bias
                sigmoid = 1 / (1 + math.exp(-argument))
                activation = math.tanh(kappa * sigmoid)
                alpha, beta = config["alpha"], config["beta"][1]
                constant = alpha * (1 - alpha) * math.tanh(beta)
                expected = constant + alpha * activation
                derivative = alpha * (1 - activation ** 2) * kappa * sigmoid * (1 - sigmoid)
                reverse = flow.reverse(trace, np.zeros(12), np.array([0., 1.]), np.zeros((2, 2)))
                key = f"w={weight},theta={bias},s={sample}"
                mask = flow.parameter_mask(config)
                forbidden_gradient = max(float(np.abs(reverse[name][~mask]).max()) for name in ("Z", "H"))
                check("restricted_gradient " + key, forbidden_gradient, 0.)
                check("two_step_value " + key, abs(trace["b"][2, 1] - expected), 2e-15)
                check("weight_derivative " + key, abs(reverse["W"][1, 0] - derivative * sample), 2e-15)
                check("boundary_derivative " + key, abs(reverse["b0"][0] - derivative * weight), 2e-15)
                check("bias_derivative " + key, abs(reverse["u"][:, 1].sum() - derivative), 2e-15)
                check("unit_mass " + key, float(np.max(np.abs(trace["mass"] - 1))), 5e-15)
                check("nonnegative_mass " + key, max(0., -float(trace["x"].min())), 0.)
                check("bounded_filter " + key, max(0., float(np.abs(trace["eta"]).max()) - .5), 0.)
                decoded = np.arctanh((trace["b"][1:] - (1 - alpha) * trace["b"][:-1]) / alpha)
                check("local_projection_decode " + key,
                      float(np.max(np.abs(decoded - trace["eta"]))), 3e-15)
                rows.append({"weight": weight, "bias": bias, "source_boundary": sample,
                             "kappa": kappa, "actual": float(trace["b"][2, 1]), "expected": expected,
                             "actual_W_derivative": float(reverse["W"][1, 0]),
                             "actual_source_derivative": float(reverse["b0"][0]),
                             "actual_bias_derivative": float(reverse["u"][:, 1].sum()),
                             "expected_ridge_derivative": derivative,
                             "hidden_bias_input": float(u[0, 1])})

    fd_rows = []
    for weight in [-2., 1.5]:
        for sample in [-.75, .125, 1.]:
            config, u, x0, b0, _ = fixture(weight, .3, sample)
            trace = flow.forward(config, u, x0, b0)
            reverse = flow.reverse(trace, np.zeros(12), np.array([0., 1.]), np.zeros((2, 2)))
            step = 1e-4
            for name in ["weight", "source_boundary", "bias"]:
                values, coordinates = [], []
                for sign in [-1, 1]:
                    cp, up, bp = copy.deepcopy(config), u.copy(), b0.copy()
                    if name == "weight":
                        cp["W"][1, 0] += sign * step
                        coordinates.append(cp["W"][1, 0])
                    elif name == "source_boundary":
                        bp[0] += sign * step
                        coordinates.append(bp[0])
                    else:
                        up[:, 1] += sign * step
                        coordinates.append(up[0, 1])
                    values.append(float(flow.forward(cp, up, x0, bp)["b"][2, 1]))
                fd = (values[1] - values[0]) / (coordinates[1] - coordinates[0])
                analytic = {"weight": reverse["W"][1, 0], "source_boundary": reverse["b0"][0],
                            "bias": reverse["u"][:, 1].sum()}[name]
                check(f"finite_difference {name} w={weight},s={sample}", abs(fd - analytic), 2e-11)
                fd_rows.append({"coordinate": name, "weight": weight, "sample": sample,
                                "plus_minus_coordinates": [float(x) for x in coordinates],
                                "plus_minus_outputs": values, "finite_difference": fd,
                                "adjoint": float(analytic)})

    config, u, x0, b0, _ = fixture(2., .3, .25, steps=3)
    base = flow.forward(config, u, x0, b0)
    direction = np.zeros(12)
    direction[1], direction[2] = 1., -1.
    tangent = flow.jvp(base, {"x0": direction})
    check("remote_x_one_step_zero", float(np.abs(tangent["dx"][1, 5:]).max()), 0.)
    check("remote_b_first_two_steps_zero", float(np.abs(tangent["db"][:3, 1]).max()), 0.)
    reached_x = float(np.linalg.norm(tangent["dx"][2, 5:], ord=1))
    reached_b = float(abs(tangent["db"][3, 1]))
    check("remote_x_two_step_nonzero", 0. if reached_x > 1e-8 else 1., 0., magnitude=reached_x)
    check("remote_b_three_step_nonzero", 0. if reached_b > 1e-10 else 1., 0., magnitude=reached_b)
    changed = flow.forward(config, u, x0 + .01 * direction, b0)
    check("finite_perturbation_remote_x_one_step_zero", float(np.abs(changed["x"][1, 5:] - base["x"][1, 5:]).max()), 0.)
    check("finite_perturbation_remote_b_first_two_steps_zero", float(np.abs(changed["b"][:3, 1] - base["b"][:3, 1]).max()), 0.)

    return {
        "schema": "hcsn.boundary_only.representation_verification.v2",
        "scope": "Two-cell witnesses of the arbitrary-width theoretical construction; no task training or speed claim",
        "sources": [identity(ROOT / "boundary_only.py"), identity(FROZEN / "coupled_flow.py"),
                    identity(FROZEN / "population_flow.py"), identity(Path(__file__))],
        "communication_schema": flow.COMMUNICATION_SCHEMA,
        "difference_from_v1": "All forward, reverse and JVP calls now use strict architecture validation; each returned Z/H VJP is checked on forbidden entries",
        "python": sys.version, "numpy": np.__version__,
        "sample_entry": "Only source b0; u constant across samples for each fixed ridge",
        "value_gradient_cases": len(rows), "finite_difference_cases": len(fd_rows),
        "checks": checks, "failures": failures, "passed": not failures,
        "rows": rows, "finite_difference_rows": fd_rows,
        "causal_tangent": {"dx": tangent["dx"].tolist(), "db": tangent["db"].tolist()},
        "elapsed_seconds": time.perf_counter() - started,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Refusing to overwrite an existing verification result")
    result = verify()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: result[key] for key in ("passed", "value_gradient_cases", "finite_difference_cases", "failures", "elapsed_seconds")}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
