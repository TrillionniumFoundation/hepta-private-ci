#!/usr/bin/env python3
"""Verify the actual pure NumPy solver body against independent LAPACK solves.

AST extraction avoids importing unavailable torch in this CPU-only verifier;
it executes the exact centered_ridge source, whose file SHA is retained.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path

import numpy as np


def main(args):
    source = Path(args.source).read_text()
    tree = ast.parse(source)
    selected = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "centered_ridge"]
    constants = [node for node in tree.body if isinstance(node, ast.Assign) and
                 any(isinstance(child, ast.Name) and child.id in ("RIDGE", "TARGET_SCALE") for child in ast.walk(node.targets[0]))]
    if len(selected) != 1 or len(constants) != 1:
        raise ValueError("solver extraction contract changed")
    namespace = {"np": np}
    exec(compile(ast.Module(body=constants + selected, type_ignores=[]), str(args.source), "exec"), namespace)
    solver, regularization = namespace["centered_ridge"], namespace["RIDGE"]
    rng = np.random.default_rng(921001)
    cases = []
    x = rng.normal(size=(127, 60))
    x[:, 6:] = np.tile(x[:, :6], (1, 9))
    fixtures = [("rank_deficient_60", x, rng.normal(size=(127, 21))),
                ("full_rank_72", rng.normal(size=(193, 72)), rng.normal(size=(193, 1))),
                ("constant_features", np.ones((31, 12)), rng.normal(size=(31, 3)))]
    for name, features, target in fixtures:
        (mean, scale, weight, intercept), stats = solver(features, target, lambda: None)
        normalized = (features - mean) / scale
        reference = np.linalg.solve(normalized.T @ normalized / len(features) + regularization * np.eye(features.shape[1]),
                                    normalized.T @ (target - target.mean(0)) / len(features))
        error = float(np.max(np.abs(weight - reference)))
        assert error < 2e-9
        (shift_mean, shift_scale, shift_weight, shift_intercept), _ = solver(features + 13., target + 7.25, lambda: None)
        pred = normalized @ weight + intercept
        shifted = ((features + 13. - shift_mean) / shift_scale) @ shift_weight + shift_intercept
        translation_error = float(np.max(np.abs(shifted - pred - 7.25)))
        assert translation_error < 2e-9
        cases.append({"case": name, "reference_weight_max_error": error,
                      "translation_prediction_max_error": translation_error, "accounting": stats})
    x = np.linspace(-1., 1., 129)[:, None]
    (mean, scale, weight, intercept), stats = solver(x, 3. * x + 2., lambda: None)
    analytic_error = abs(float(weight[0, 0] - 3 * scale[0] / (1 + regularization)))
    assert analytic_error < 1e-12 and abs(float(intercept[0]) - 2.) < 1e-12
    cases.append({"case": "analytic_shrinkage_unpenalized_intercept", "error": analytic_error, "accounting": stats})
    try:
        solver(np.asarray([[float("nan")]]), np.zeros((1, 1)), lambda: None)
    except ValueError:
        rejected_nan = True
    else:
        raise AssertionError("nonfinite input accepted")
    output = {"schema": "ridge-numeric-witness-v1", "source_sha256": hashlib.sha256(source.encode()).hexdigest(),
              "verifier_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "numpy": np.__version__, "cases": cases, "nonfinite_rejected": rejected_nan,
              "complete": True, "scope": "Exact solver source only. Does not execute torch, CUDA or neural policy inference."}
    Path(args.output).write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"complete": True, "numeric_cases": len(cases), "nonfinite_rejected": rejected_nan}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", required=True)
    main(parser.parse_args())
